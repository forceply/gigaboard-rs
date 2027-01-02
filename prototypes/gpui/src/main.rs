#![forbid(unsafe_code)]
//! Isolated GPUI experiment: presentation and platform input only. All chess
//! rules and mutable board history are owned by the neutral GigaBoard model.
use gigaboard_rs::{
    BoardAction, BoardModel, Color, Orientation, PieceView, Promotion, Role as ChessRole,
};
use gpui_kit::component::button::*;
use gpui_kit::component::live_region::LiveRegion;
use gpui_kit::component::*;
use gpui_kit::prelude::FluentBuilder as _;
use gpui_kit::*;
use sha2::{Digest, Sha256};
use std::{sync::Arc, time::Instant};
mod frame_probe;
use frame_probe::FrameProbe;

const PIECES: [&[u8]; 12] = [
    include_bytes!("../../../assets/pieces/wP.svg"),
    include_bytes!("../../../assets/pieces/wN.svg"),
    include_bytes!("../../../assets/pieces/wB.svg"),
    include_bytes!("../../../assets/pieces/wR.svg"),
    include_bytes!("../../../assets/pieces/wQ.svg"),
    include_bytes!("../../../assets/pieces/wK.svg"),
    include_bytes!("../../../assets/pieces/bP.svg"),
    include_bytes!("../../../assets/pieces/bN.svg"),
    include_bytes!("../../../assets/pieces/bB.svg"),
    include_bytes!("../../../assets/pieces/bR.svg"),
    include_bytes!("../../../assets/pieces/bQ.svg"),
    include_bytes!("../../../assets/pieces/bK.svg"),
];
const PROMOTIONS: [(Promotion, &str); 4] = [
    (Promotion::Queen, "Queen"),
    (Promotion::Rook, "Rook"),
    (Promotion::Bishop, "Bishop"),
    (Promotion::Knight, "Knight"),
];

fn index(piece: PieceView) -> usize {
    let side = usize::from(piece.color == Color::Black) * 6;
    side + match piece.role {
        ChessRole::Pawn => 0,
        ChessRole::Knight => 1,
        ChessRole::Bishop => 2,
        ChessRole::Rook => 3,
        ChessRole::Queen => 4,
        ChessRole::King => 5,
    }
}

fn algebraic(square: u8) -> String {
    format!("{}{}", char::from(b'a' + square % 8), square / 8 + 1)
}

fn visual_square(orientation: Orientation, row: u8, col: u8) -> u8 {
    match orientation {
        Orientation::White => (7 - row) * 8 + col,
        Orientation::Black => row * 8 + (7 - col),
    }
}

// The reviewed independent egui reference uses the same edge-preserving halo.
// Shared originals remain byte-identical, including their license and line endings.
const HALO_STYLE: &str =
    ".halo{fill:none;stroke:#ffffff;stroke-width:9.2;stroke-linejoin:round;stroke-linecap:round}\n";
fn high_contrast_svg(original: &[u8]) -> Vec<u8> {
    let text = std::str::from_utf8(original).expect("verified project SVG is UTF-8");
    let style_end = text.find("<style>").expect("embedded SVG style") + "<style>".len();
    let tail = &text[style_end..];
    let insertion = style_end
        + if tail.starts_with("\r\n") {
            2
        } else if tail.starts_with('\n') {
            1
        } else {
            0
        };
    let (before, after) = text.split_at(insertion);
    let styled = format!("{before}{HALO_STYLE}{after}");
    let mut out = String::with_capacity(styled.len() + 1024);
    for segment in styled.split_inclusive("/>") {
        if segment.ends_with("class=\"edge\"/>") {
            let start = segment.rfind('<').expect("embedded edge element");
            let (prefix, edge) = segment.split_at(start);
            out.push_str(prefix);
            out.push_str(&edge.replace("class=\"edge\"", "class=\"halo\""));
            out.push_str(edge);
        } else {
            out.push_str(segment);
        }
    }
    out.into_bytes()
}

fn piece_device_side(square_side: f32, display_scale: f32) -> i32 {
    (square_side * 0.91 * display_scale)
        .round()
        .clamp(1., 1024.) as i32
}

struct PieceImages {
    normal_svg: Vec<ParsedSvg>,
    contrast_svg: Vec<ParsedSvg>,
    raster_side: i32,
    normal: Vec<Arc<RenderImage>>,
    contrast: Vec<Arc<RenderImage>>,
}
impl PieceImages {
    fn new(cx: &App) -> Self {
        let renderer = cx.svg_renderer();
        let parse = |bytes: &[u8]| renderer.parse_svg(bytes).expect("verified bundled SVG");
        Self {
            normal_svg: PIECES.iter().map(|bytes| parse(bytes)).collect(),
            contrast_svg: PIECES
                .iter()
                .map(|bytes| parse(&high_contrast_svg(bytes)))
                .collect(),
            raster_side: 0,
            normal: Vec::new(),
            contrast: Vec::new(),
        }
    }

    fn ensure(&mut self, side: i32, high_contrast: bool, window: &mut Window, cx: &App) {
        // The ScaleFactor overload internally multiplies by GPUI's smooth SVG
        // factor. A fixed oversized bitmap was therefore resampled for every
        // live square. Render original color vectors to the actual device
        // extent instead, without touching input, chess state, or SVG source.
        // Keep at most one raster generation; explicit atlas eviction bounds
        // resize churn. A drag ghost may still own its single previous image.
        if self.raster_side != side {
            for image in self.normal.drain(..).chain(self.contrast.drain(..)) {
                window
                    .drop_image(image)
                    .expect("remove previous board sprite");
            }
            self.raster_side = side;
        }
        let renderer = cx.svg_renderer();
        let load = |svg: &ParsedSvg| {
            let extent = size(DevicePixels(side), DevicePixels(side));
            let image = renderer
                .render_parsed(svg, SvgSize::ExactSize(extent))
                .expect("verified bundled SVG rendered successfully");
            assert_eq!(image.size(0), extent, "exact native piece raster extent");
            image
        };
        if self.normal.is_empty() {
            self.normal = self.normal_svg.iter().map(load).collect();
        }
        if high_contrast && self.contrast.is_empty() {
            self.contrast = self.contrast_svg.iter().map(load).collect();
        }
    }

    fn get(&self, piece: PieceView, halo: bool) -> Arc<RenderImage> {
        let i = index(piece);
        if halo {
            self.contrast[i].clone()
        } else {
            self.normal[i].clone()
        }
    }
}

#[derive(Clone)]
struct DragOrigin {
    square: u8,
    image: Arc<RenderImage>,
    side: f32,
}
struct Ghost(DragOrigin);
impl Render for Ghost {
    fn render(&mut self, _: &mut Window, _: &mut Context<Self>) -> impl IntoElement {
        img(self.0.image.clone()).size(px(self.0.side)).opacity(0.9)
    }
}

#[derive(Clone, Copy)]
enum FocusIntent {
    Promotion(u8, u8),
    Board(u8),
}

struct NativeBoard {
    audit: bool,
    render_serial: u64,
    frame_probe: Option<FrameProbe>,
    explicit_accessible_focus: bool,
    model: BoardModel,
    start_fen: Option<String>,
    images: PieceImages,
    square_focus: [FocusHandle; 64],
    choice_focus: [FocusHandle; 5],
    promotion_panel_focus: FocusHandle,
    _square_subscriptions: Vec<Subscription>,
    pending: Option<(u8, u8)>,
    message: String,
    high_contrast: bool,
    scale: u32,
    dark: bool,
    board_square_side: u32,
    layout_ready: bool,
    last_layout_receipt: Option<(u32, u32, u32, u32)>,
}
impl NativeBoard {
    fn new(
        start_fen: Option<String>,
        audit: bool,
        probe: bool,
        started: Instant,
        window: &mut Window,
        cx: &mut Context<Self>,
    ) -> Self {
        let model = match &start_fen {
            Some(fen) => BoardModel::from_fen(fen).expect("invalid explicit fixture FEN"),
            None => BoardModel::startpos(),
        };
        let square_focus = std::array::from_fn(|_| cx.focus_handle().tab_stop(false));
        let choice_focus = std::array::from_fn(|_| cx.focus_handle().tab_stop(true));
        let promotion_panel_focus = cx.focus_handle().tab_stop(false);
        let mut subscriptions = Vec::with_capacity(64);
        for (i, handle) in square_focus.iter().enumerate() {
            let square = i as u8;
            subscriptions.push(cx.on_focus(handle, window, move |this, _, cx| {
                // Native AT direct focus and keyboard Tab use the same model
                // focus identity, not an adapter-only fake focused square.
                if this.pending.is_none() && this.model.focused_square() != square {
                    let _ = this.model.focus_square(square);
                    cx.notify();
                }
            }));
        }
        let dark = ThemeMode::from(window.appearance()).is_dark();
        Theme::change(ThemeMode::from(window.appearance()), Some(window), cx);
        window.set_window_title("GigaBoard Rust · GPUI prototype");
        let images = PieceImages::new(cx);
        let frame_probe = probe.then(|| FrameProbe::new(&model, started));
        let this = Self {
            audit,
            render_serial: 0,
            frame_probe,
            explicit_accessible_focus: false,
            model,
            start_fen,
            images,
            square_focus,
            choice_focus,
            promotion_panel_focus,
            _square_subscriptions: subscriptions,
            pending: None,
            message: "Ready".into(),
            high_contrast: false,
            scale: 100,
            dark,
            board_square_side: 25,
            layout_ready: false,
            last_layout_receipt: None,
        };
        this.audit_state("initial", "ready");
        if probe {
            let weak = cx.weak_entity();
            window.on_next_frame(move |window, cx| {
                let _ = weak.update(cx, |this, cx| this.start_frame_probe(window, cx));
            });
        }
        this
    }

    fn audit_state(&self, event: &str, result: &str) {
        if !self.audit {
            return;
        }
        let board = self.model.board96().expect("shared checked board");
        println!(
            "{}",
            serde_json::json!({
                "type": "native-ui-event", "toolkit": "gpui",
                "event": event, "result": result,
                "board96_sha256": format!("{:x}", Sha256::digest(board)),
                "focus": self.model.focused_square(),
                "selected": self.model.selected_square(),
                "orientation": format!("{:?}", self.model.orientation()),
                "side_to_move": format!("{:?}", self.model.side_to_move()),
                "pending_promotion": self.pending,
            })
        );
        use std::io::Write as _;
        let _ = std::io::stdout().flush();
    }

    fn start_frame_probe(&mut self, window: &mut Window, cx: &mut Context<Self>) {
        let Some(probe) = &mut self.frame_probe else {
            return;
        };
        if self.layout_ready && probe.record_first_observed_frame(self.render_serial) {
            self.frame_probe_next(window, cx);
        } else if probe.retry_startup_callback() {
            cx.notify();
            let weak = cx.weak_entity();
            window.on_next_frame(move |window, cx| {
                let _ = weak.update(cx, |this, cx| this.start_frame_probe(window, cx));
            });
        } else {
            // Return an explicitly failed receipt; the actual test gate
            // rejects this instead of waiting forever or emitting timings.
            println!(
                "{}",
                probe.report(
                    self.model.board96().expect("start board"),
                    window.viewport_size(),
                    window.scale_factor()
                )
            );
            cx.quit();
        }
    }

    fn frame_probe_next(&mut self, window: &mut Window, cx: &mut Context<Self>) {
        let Some(probe) = &mut self.frame_probe else {
            return;
        };
        if probe.finished() {
            let actual = self.model.board96().expect("final board");
            println!(
                "{}",
                probe.report(actual, window.viewport_size(), window.scale_factor())
            );
            cx.quit();
            return;
        }
        let previous_render = self.render_serial;
        let started = Instant::now();
        let label = probe.apply_phase(&mut self.model);
        let model_ms = started.elapsed().as_secs_f64() * 1000.;
        self.message = label.into();
        cx.notify();
        let weak = cx.weak_entity();
        window.on_next_frame(move |window, cx| {
            let elapsed_ms = started.elapsed().as_secs_f64() * 1000.;
            let _ = weak.update(cx, |this, cx| {
                if let Some(probe) = &mut this.frame_probe {
                    probe.record_frame(previous_render, this.render_serial, model_ms, elapsed_ms);
                }
                this.frame_probe_next(window, cx);
            });
        });
    }

    fn schedule_observed_focus(
        weak: WeakEntity<Self>,
        baseline: u64,
        intent: FocusIntent,
        attempts: u8,
        window: &mut Window,
    ) {
        window.on_next_frame(move |window, cx| {
            let again = weak.clone();
            let _ = weak.update(cx, |this, cx| {
                let handle = match intent {
                    FocusIntent::Promotion(from, to) if this.pending == Some((from, to)) => {
                        this.choice_focus[0].clone()
                    }
                    FocusIntent::Board(square)
                        if this.pending.is_none() && this.model.focused_square() == square =>
                    {
                        this.square_focus[usize::from(square)].clone()
                    }
                    _ => return, // obsolete promotion/restore request
                };
                if this.render_serial > baseline {
                    handle.focus(window, cx);
                    this.audit_state("focus", "rendered focus restored");
                    cx.notify();
                } else if attempts < 3 {
                    cx.notify();
                    Self::schedule_observed_focus(again, baseline, intent, attempts + 1, window);
                } else {
                    this.message = "Native focus restoration unavailable".into();
                    this.audit_state("focus", "focus request failed");
                    cx.notify();
                }
            });
        });
    }

    fn focus_model_square(&mut self, window: &mut Window, cx: &mut Context<Self>) {
        self.square_focus[usize::from(self.model.focused_square())].focus(window, cx);
        self.audit_state("focus", "focused");
        cx.notify();
    }

    fn status(
        &mut self,
        action: std::result::Result<BoardAction, impl std::fmt::Debug>,
        focus_now: bool,
        window: &mut Window,
        cx: &mut Context<Self>,
    ) {
        self.message = match action {
            Ok(BoardAction::Moved { from, to, .. }) => {
                self.pending = None;
                let _ = self.model.focus_square(to);
                format!("{} to {}", algebraic(from), algebraic(to))
            }
            Ok(BoardAction::Selected(sq)) => format!("{} selected", self.model.square_label(sq)),
            Ok(BoardAction::Deselected) => "Selection cleared".into(),
            Ok(BoardAction::PromotionRequired { from, to }) => {
                self.pending = Some((from, to));
                // on_next_frame is delivered ahead of the upcoming draw
                // on this pinned native scheduler. Require an observed new
                // view render so the promotion controls actually exist.
                Self::schedule_observed_focus(
                    cx.weak_entity(),
                    self.render_serial,
                    FocusIntent::Promotion(from, to),
                    0,
                    window,
                );
                "Choose promotion piece".into()
            }
            Ok(BoardAction::Rejected) => "Illegal move".into(),
            Ok(BoardAction::Unchanged) => "Ready".into(),
            Err(_) => "Move rejected".into(),
        };
        self.audit_state("action", &self.message);
        if focus_now && self.pending.is_none() {
            self.focus_model_square(window, cx);
        }
        cx.notify();
    }

    fn select(&mut self, square: u8, window: &mut Window, cx: &mut Context<Self>) {
        if self.pending.is_some() {
            return;
        }
        let _ = self.model.focus_square(square);
        let action = self.model.select_square(square);
        self.status(action, true, window, cx);
        self.audit_state("select", &self.message);
    }

    fn drop_piece(&mut self, from: u8, to: u8, window: &mut Window, cx: &mut Context<Self>) {
        if self.pending.is_some() {
            return;
        }
        let _ = self.model.focus_square(to);
        let action = self.model.attempt_move(from, to, None);
        self.status(action, true, window, cx);
        self.audit_state("drag-drop", &self.message);
    }

    fn promotion(
        &mut self,
        choice: Option<Promotion>,
        window: &mut Window,
        cx: &mut Context<Self>,
    ) {
        let Some((from, to)) = self.pending.take() else {
            return;
        };
        if let Some(choice) = choice {
            let action = self.model.attempt_move(from, to, Some(choice));
            self.status(action, false, window, cx);
        } else {
            self.model.cancel_selection();
            let _ = self.model.focus_square(from);
            self.message = "Promotion cancelled".into();
            cx.notify();
        }
        self.audit_state("promotion", &self.message);
        if self.pending.is_none() {
            // Underlying square handles were deliberately absent while the
            // promotion focus trap existed. Restore native focus after the
            // real board has been reattached, guarding a stale request.
            let square = self.model.focused_square();
            Self::schedule_observed_focus(
                cx.weak_entity(),
                self.render_serial,
                FocusIntent::Board(square),
                0,
                window,
            );
        }
    }

    fn board_key(&mut self, event: &KeyDownEvent, window: &mut Window, cx: &mut Context<Self>) {
        if self.pending.is_some()
            || event.keystroke.modifiers.modified()
            || window.default_prevented()
        {
            return;
        }
        match event.keystroke.key.as_str() {
            "left" => {
                self.model.focus_step(-1, 0);
                self.focus_model_square(window, cx);
            }
            "right" => {
                self.model.focus_step(1, 0);
                self.focus_model_square(window, cx);
            }
            "up" => {
                self.model.focus_step(0, -1);
                self.focus_model_square(window, cx);
            }
            "down" => {
                self.model.focus_step(0, 1);
                self.focus_model_square(window, cx);
            }
            // The focused cell's on_click owns Enter/Space activation as well
            // as pointer and assistive-technology activation. GPUI emits its
            // keyboard click on key-up. Handling key-down here too can toggle
            // a selection twice for one physical keypress.
            "escape" => {
                self.model.cancel_selection();
                self.message = "Selection cleared".into();
                cx.notify();
            }
            _ => return,
        }
        window.prevent_default();
        cx.stop_propagation();
    }

    fn promotion_key(&mut self, event: &KeyDownEvent, window: &mut Window, cx: &mut Context<Self>) {
        if self.pending.is_none() {
            return;
        }
        let key = event.keystroke.key.as_str();
        let choice = match key {
            "q" => Some(Promotion::Queen),
            "r" => Some(Promotion::Rook),
            "b" => Some(Promotion::Bishop),
            "n" => Some(Promotion::Knight),
            "escape" => None,

            _ => return,
        };
        if event.keystroke.modifiers.modified() {
            return;
        }
        self.promotion(choice, window, cx);
        window.prevent_default();
        cx.stop_propagation();
    }

    fn square(
        &self,
        row: u8,
        col: u8,
        side: f32,
        window: &Window,
        cx: &mut Context<Self>,
        targets: &[u8],
    ) -> AnyElement {
        let square = visual_square(self.model.orientation(), row, col);
        let piece = self.model.piece_at(square);
        let light = (square % 8 + square / 8) % 2 == 1;
        let bg = if self.high_contrast {
            if light { 0xffffff } else { 0x000000 }
        } else if light {
            0xeeeed2
        } else {
            0x769656
        };
        let chosen = self.model.selected_square() == Some(square);
        let last = self
            .model
            .last_move()
            .is_some_and(|(from, to)| from == square || to == square);
        let focused = self.square_focus[usize::from(square)].is_focused(window)
            && (window.last_input_was_keyboard() || self.explicit_accessible_focus);
        let target = targets.contains(&square);
        let roving = self.pending.is_none() && self.model.focused_square() == square;
        let handle = self.square_focus[usize::from(square)]
            .clone()
            .tab_stop(roving);
        let coord = algebraic(square);
        let description = [
            chosen.then_some("selected"),
            last.then_some("last move"),
            target.then_some("legal destination"),
        ]
        .into_iter()
        .flatten()
        .collect::<Vec<_>>()
        .join(", ");
        let mut cell = div()
            .id(("square", usize::from(square)))
            .role(Role::GridCell)
            .accessibility_id(format!("square-{coord}"))
            .aria_label(self.model.square_label(square))
            .aria_description(description)
            .aria_row_index(usize::from(row))
            .aria_column_index(usize::from(col))
            .aria_selected(chosen)
            .relative()
            .size(px(side))
            .flex_none()
            .bg(rgb(bg))
            .items_center()
            .justify_center()
            .flex()
            .when(self.pending.is_none(), |cell| {
                cell.track_focus(&handle)
                    .tab_stop(roving)
                    .on_key_down(
                        cx.listener(|this, event, window, cx| this.board_key(event, window, cx)),
                    )
                    .on_click(cx.listener(move |this, event: &ClickEvent, window, cx| {
                        // Native AT activation is represented as a keyboard click.
                        // Pointer-only use retains selected/last-move marks without
                        // a permanent keyboard-navigation outline.
                        this.explicit_accessible_focus = event.is_keyboard();
                        this.select(square, window, cx);
                    }))
                    .on_drop(cx.listener(move |this, dragged: &DragOrigin, window, cx| {
                        this.explicit_accessible_focus = false;
                        this.drop_piece(dragged.square, square, window, cx);
                    }))
            });
        // Non-color shape affordances: separate line rings, dot targets, and
        // distinct high-visible focus. Never use a background tint alone.
        if last {
            cell = cell.child(div().absolute().size_full().bg(if self.high_contrast {
                rgba(0xffff0099)
            } else {
                rgba(0xffff3373)
            }));
        }
        if let Some(piece) = piece {
            let image = self.images.get(piece, self.high_contrast && !light);
            let piece_side = self.images.raster_side as f32 / window.scale_factor();
            cell = cell.child(img(image.clone()).size(px(piece_side)));
            if piece.color == self.model.side_to_move() && self.pending.is_none() {
                cell = cell.on_drag(
                    DragOrigin {
                        square,
                        image,
                        side: piece_side,
                    },
                    |origin, _, _, cx| cx.new(|_| Ghost(origin.clone())),
                );
            }
        }
        if target {
            let mark =
                if piece.is_some() {
                    div()
                        .absolute()
                        .size_full()
                        .border_4()
                        .border_color(if self.high_contrast {
                            rgb(0xff3030)
                        } else {
                            rgb(0x35452a)
                        })
                } else {
                    div().absolute().size(px(side * 0.24)).rounded_full().bg(
                        if self.high_contrast {
                            rgb(0xff3030)
                        } else {
                            rgb(0x273919)
                        },
                    )
                };
            cell = cell.child(mark);
        }
        if chosen {
            cell = cell.child(div().absolute().size_full().border_4().border_color(
                if self.high_contrast {
                    rgb(0x00eaff)
                } else {
                    rgb(0x14551e)
                },
            ));
        }
        if focused {
            cell = cell.child(
                div()
                    .absolute()
                    .size_full()
                    .border_4()
                    .border_color(rgb(0x143bff))
                    .child(
                        div()
                            .absolute()
                            .size_full()
                            .border_2()
                            .border_color(rgb(0xffffff)),
                    ),
            );
        }
        // Same inside-edge coordinate arrangement as GigaBoard JS, reversed
        // with orientation. A visual-only label is already in the cell name.
        let coordinate_color = if self.high_contrast {
            if light { 0x000000 } else { 0xffffff }
        } else if light {
            0x425929
        } else {
            0xffffff
        };
        let coordinate_size = (side * 0.22).clamp(11., 22.);
        // The coordinate remains legible even over a piece or move tint.
        // Match the high-contrast foreground to an opaque tiny backing.
        let coordinate_backing = if self.high_contrast {
            if light { 0xffffff } else { 0x000000 }
        } else if light {
            0xeeeed2
        } else {
            0x425929
        };
        if row == 7 {
            cell = cell.child(
                div()
                    .absolute()
                    .right(px(2.))
                    .bottom(px(1.))
                    .text_size(px(coordinate_size))
                    .font_semibold()
                    .text_color(rgb(coordinate_color))
                    .bg(rgb(coordinate_backing))
                    .rounded(px(1.5))
                    .px(px(1.))
                    .child(coord.chars().next().expect("coordinate letter").to_string()),
            );
        }
        if col == 0 {
            cell = cell.child(
                div()
                    .absolute()
                    .left(px(2.))
                    .top(px(1.))
                    .text_size(px(coordinate_size))
                    .font_semibold()
                    .text_color(rgb(coordinate_color))
                    .bg(rgb(coordinate_backing))
                    .rounded(px(1.5))
                    .px(px(1.))
                    .child(coord.chars().nth(1).expect("coordinate digit").to_string()),
            );
        }
        cell.into_any_element()
    }

    fn board(&self, side: f32, window: &Window, cx: &mut Context<Self>) -> AnyElement {
        let targets = self.model.legal_targets();
        let mut board = div().id("chessboard").role(Role::Grid).accessibility_id("chessboard")
            .aria_label("Chessboard").aria_row_count(8).aria_column_count(8)
            .aria_description(format!("{} at bottom. Arrow keys explore squares. Enter or Space selects and moves. Escape clears selection.", match self.model.orientation() { Orientation::White => "White", Orientation::Black => "Black" }))
            .flex().flex_col().flex_none().size(px(side * 8.));
        for row in 0..8u8 {
            // Use the raw rank for the parent identity so flipping reorders
            // existing rank/cell identities instead of reparenting every
            // square to a different visual-row ID. Aria row index is visual.
            let raw_rank = visual_square(self.model.orientation(), row, 0) / 8;
            let mut line = div()
                .id(("rank", usize::from(raw_rank)))
                .role(Role::Row)
                .aria_row_index(usize::from(row))
                .flex()
                .flex_row()
                .flex_none();
            for col in 0..8u8 {
                line = line.child(self.square(row, col, side, window, cx, &targets));
            }
            board = board.child(line);
        }
        board.into_any_element()
    }

    fn promotion_panel(&self, cx: &mut Context<Self>) -> AnyElement {
        let factor = self.scale as f32 / 100.;
        let mut row = div().flex().flex_wrap().gap(px(6.));
        for (i, (promotion, name)) in PROMOTIONS.iter().copied().enumerate() {
            row = row.child(
                scaled_button(("promote", i), name, factor)
                    .track_focus(&self.choice_focus[i])
                    .on_click(cx.listener(move |this, _, window, cx| {
                        this.promotion(Some(promotion), window, cx)
                    })),
            );
        }
        row = row.child(
            scaled_button("cancel-promotion", "Cancel", factor)
                .track_focus(&self.choice_focus[4])
                .on_click(cx.listener(|this, _, window, cx| this.promotion(None, window, cx))),
        );
        div()
            .id("promotion-dialog")
            .flex_none()
            .max_w_full()
            .role(Role::Dialog)
            .aria_label("Choose promotion")
            .on_key_down(
                cx.listener(|this, event, window, cx| this.promotion_key(event, window, cx)),
            )
            .p(px(8.))
            .rounded_lg()
            .border_1()
            .border_color(rgb(0x697083))
            .flex()
            .flex_col()
            .gap(px(6.))
            .child(
                div()
                    .font_semibold()
                    .text_size(px(16. * factor))
                    .child("Choose promotion"),
            )
            .child(row)
            .focus_trap("promotion-focus-trap", &self.promotion_panel_focus)
            .into_any_element()
    }
}
// GPUI Kit's RootPlugin resets the window rem size to the theme font on
// prepare; use explicit actual text/control pixels for this local user setting.
fn scaled_button(id: impl Into<ElementId>, label: &str, factor: f32) -> Button {
    Button::new(id)
        .with_size(gpui_kit::component::Size::Large)
        .h(px(44. * factor))
        .min_w(px(44. * factor))
        .accessibility_label(label.to_owned())
        .child(div().text_size(px(16. * factor)).child(label.to_owned()))
}

// Independent vector glyphs in the same compact visual language as our
// egui reference. The native Button owns keyboard, focus, AX and pointer
// activation. Icons are presentation only; no second click or focus handler.
const RESET_ICON: &[u8] = br#"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 10a9 9 0 1 1 3 8M3 4v6h6"/></svg>"#;
const UNDO_ICON: &[u8] = br#"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m9 5-6 6 6 6M3 11h11a6 6 0 0 1 6 6"/></svg>"#;
const REDO_ICON: &[u8] = br#"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m15 5 6 6-6 6M21 11H10a6 6 0 0 0-6 6"/></svg>"#;
const FLIP_ICON: &[u8] = br#"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M8 20V4M3 9l5-5 5 5M16 4v16M11 15l5 5 5-5"/></svg>"#;
const CONTRAST_ICON: &[u8] = br#"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="8.5" fill="none"/><path d="M12 3.5a8.5 8.5 0 0 0 0 17Z" fill="currentColor" stroke="none"/></svg>"#;

fn toolbar_button(id: impl Into<ElementId>, label: &str, factor: f32) -> Button {
    Button::new(id)
        .with_size(gpui_kit::component::Size::Large)
        .w(px(44. * factor))
        .h(px(44. * factor))
        .px(px(4. * factor))
        .py(px(4. * factor))
        .accessibility_label(label.to_owned())
        .tooltip(label.to_owned())
}

fn toolbar_icon(id: impl Into<ElementId>, label: &str, glyph: &[u8], factor: f32) -> Button {
    toolbar_button(id, label, factor).child(Icon::default().data(glyph).size(px(24. * factor)))
}

fn status_text(message: &str, side_to_move: &str) -> String {
    if message == "Ready" {
        side_to_move.to_owned()
    } else {
        format!("{message} · {side_to_move}")
    }
}

fn square_side_for_slot(width: u32, height: u32) -> u32 {
    (width.min(height) / 8).clamp(1, 256)
}

impl NativeBoard {
    fn observed_board_slot(&mut self, width: u32, height: u32, cx: &mut Context<Self>) {
        let side = square_side_for_slot(width, height);
        if self.board_square_side != side {
            self.board_square_side = side;
            self.layout_ready = false;
            cx.notify();
            return;
        }
        self.layout_ready = true;
        let receipt = (width, height, side, self.scale);
        if self.last_layout_receipt != Some(receipt) {
            self.last_layout_receipt = Some(receipt);
            if self.audit {
                println!(
                    "{}",
                    serde_json::json!({
                        "type": "native-layout-fit",
                        "slot_width": width,
                        "slot_height": height,
                        "square_side": side,
                        "text_scale": self.scale,
                    })
                );
            }
        }
    }
}

impl Render for NativeBoard {
    fn render(&mut self, window: &mut Window, cx: &mut Context<Self>) -> impl IntoElement {
        self.render_serial += 1;
        // Use the measured flexible slot after the real toolbar/status/modal
        // consume space. No guessed rem-scaled vertical reservation.
        let factor = self.scale as f32 / 100.;
        let side = self.board_square_side as f32;
        self.images.ensure(
            piece_device_side(side, window.scale_factor()),
            self.high_contrast,
            window,
            cx,
        );
        let weak = cx.weak_entity();
        let fg = if self.dark { 0xf2f4f7 } else { 0x17202a };
        let bg = if self.dark { 0x12161b } else { 0xf7f8fa };
        let blocked = self.pending.is_some();
        let toolbar = div()
            .flex_none()
            .w_full()
            .flex()
            .flex_wrap()
            .justify_center()
            .items_center()
            .gap(px(6.))
            .child(
                toolbar_icon("reset", "Reset", RESET_ICON, factor)
                    .disabled(blocked)
                    .tab_stop(!blocked)
                    .on_click(cx.listener(|this, _, _, cx| {
                        this.model = this
                            .start_fen
                            .as_ref()
                            .map_or_else(BoardModel::startpos, |fen| {
                                BoardModel::from_fen(fen).expect("verified initial FEN")
                            });
                        this.message = "Reset".into();
                        this.audit_state("reset", &this.message);
                        cx.notify();
                    })),
            )
            .child(
                toolbar_icon("undo", "Undo", UNDO_ICON, factor)
                    .disabled(blocked)
                    .tab_stop(!blocked)
                    .on_click(cx.listener(|this, _, _, cx| {
                        this.message = if this.model.undo() {
                            "Previous move".into()
                        } else {
                            "At start".into()
                        };
                        this.audit_state("undo", &this.message);
                        cx.notify();
                    })),
            )
            .child(
                toolbar_icon("redo", "Redo", REDO_ICON, factor)
                    .disabled(blocked)
                    .tab_stop(!blocked)
                    .on_click(cx.listener(|this, _, _, cx| {
                        this.message = if this.model.redo() {
                            "Next move".into()
                        } else {
                            "At end".into()
                        };
                        this.audit_state("redo", &this.message);
                        cx.notify();
                    })),
            )
            .child(
                toolbar_icon("flip", "Flip board", FLIP_ICON, factor)
                    .disabled(blocked)
                    .tab_stop(!blocked)
                    .on_click(cx.listener(|this, _, _, cx| {
                        this.model.flip();
                        this.message = format!(
                            "{} orientation",
                            match this.model.orientation() {
                                Orientation::White => "White",
                                Orientation::Black => "Black",
                            }
                        );
                        this.audit_state("flip", &this.message);
                        cx.notify();
                    })),
            )
            .child(
                toolbar_icon(
                    "contrast",
                    if self.high_contrast {
                        "Standard contrast"
                    } else {
                        "High contrast"
                    },
                    CONTRAST_ICON,
                    factor,
                )
                .disabled(blocked)
                .tab_stop(!blocked)
                .on_click(cx.listener(|this, _, _, cx| {
                    this.high_contrast = !this.high_contrast;
                    cx.notify();
                })),
            )
            .child(
                toolbar_button(
                    "text-size",
                    if self.scale == 100 {
                        "200% text"
                    } else {
                        "100% text"
                    },
                    factor,
                )
                .child(
                    div()
                        .font_semibold()
                        .text_size(px(13. * factor))
                        .child(format!("{}%", self.scale)),
                )
                .disabled(blocked)
                .tab_stop(!blocked)
                .on_click(cx.listener(|this, _, _, cx| {
                    this.scale = if this.scale == 100 { 200 } else { 100 };
                    cx.notify();
                })),
            );
        let side_to_move = match self.model.side_to_move() {
            Color::White => "White to move",
            Color::Black => "Black to move",
        };
        let board = self.board(side, window, cx);
        let status = div()
            .flex_none()
            .w_full()
            .flex()
            .flex_wrap()
            .justify_center()
            .items_center()
            .gap(px(8.))
            .child(
                LiveRegion::new("board-status", status_text(&self.message, side_to_move))
                    .font_semibold()
                    .text_size(px(16. * factor)),
            );
        // The absolute child does not participate in the slot's flex sizing.
        // Parent prepaint gives the actual remaining width and height, then
        // one deferred update changes only the quantized square size.
        let board_slot = div().relative().w_full().flex_1().min_h(px(200.)).child(
            div()
                .absolute()
                .inset_0()
                .flex()
                .items_center()
                .justify_center()
                .child(board),
        );
        div()
            .on_children_prepainted(move |bounds, window, app| {
                if let Some(slot) = bounds.get(2) {
                    let width = f32::from(slot.size.width).max(0.) as u32;
                    let height = f32::from(slot.size.height).max(0.) as u32;
                    let weak = weak.clone();
                    window.defer(app, move |_, app| {
                        let _ = weak.update(app, |this, cx| {
                            this.observed_board_slot(width, height, cx);
                        });
                    });
                }
            })
            .id("root-scroll")
            .size_full()
            .bg(rgb(bg))
            .text_color(rgb(fg))
            .overflow_y_scroll()
            .flex()
            .flex_col()
            .items_center()
            .gap(px(8.))
            .p(px(12.))
            .child(toolbar)
            .child(status)
            .child(board_slot)
            .when_some(self.pending, |this, _| this.child(self.promotion_panel(cx)))
    }
}

fn main() {
    let started = Instant::now();
    let mut args = std::env::args().skip(1);
    let mut fen = None;
    let mut audit = false;
    let mut probe = false;
    while let Some(arg) = args.next() {
        match arg.as_str() {
            "--fen" => {
                assert!(fen.is_none());
                fen = Some(args.next().expect("--fen needs a single FEN argument"));
            }
            "--audit" => audit = true,
            "--frame-probe" => probe = true,
            _ => panic!(
                "usage: gigaboard-rs-gpui-prototype [--fen '<FEN>'] [--audit] [--frame-probe]"
            ),
        }
    }
    assert!(
        !probe || fen.is_none(),
        "frame probe must use shared standard fixture"
    );
    assert!(
        !probe || !audit,
        "frame probe must not include diagnostic stdout per action"
    );
    gpui_kit::application()
        .with_assets(gpui_kit::assets::Assets)
        .run(move |cx| {
            gpui_kit::init(cx);
            let options = WindowOptions {
                window_bounds: Some(WindowBounds::Windowed(Bounds::centered(
                    None,
                    size(px(900.), px(780.)),
                    cx,
                ))),
                ..Default::default()
            };
            gpui_kit::open_window(options, cx, |window, cx| {
                cx.new(|cx| NativeBoard::new(fen, audit, probe, started, window, cx))
            })
            .expect("open native board window");
        });
}

#[cfg(test)]
mod tests {
    use super::{
        Orientation, PIECES, algebraic, high_contrast_svg, square_side_for_slot, visual_square,
    };

    #[test]
    fn measured_slot_uses_largest_whole_square_that_fits() {
        for (width, height, expected) in [
            (876, 680, 85),
            (736, 640, 80),
            (299, 401, 37),
            (4096, 4096, 256),
            (200, 200, 25),
        ] {
            assert_eq!(square_side_for_slot(width, height), expected);
            let extent = expected * 8;
            assert!(extent <= width.min(height));
        }
    }
    #[test]
    fn orientation_geometry_is_bijective_and_matches_a1_origin() {
        for orientation in [Orientation::White, Orientation::Black] {
            let mut squares = Vec::new();
            for row in 0..8 {
                for col in 0..8 {
                    squares.push(visual_square(orientation, row, col));
                }
            }
            squares.sort_unstable();
            assert_eq!(squares, (0..64u8).collect::<Vec<_>>());
        }
        assert_eq!(visual_square(Orientation::White, 0, 0), 56);
        assert_eq!(visual_square(Orientation::White, 7, 0), 0);
        assert_eq!(visual_square(Orientation::Black, 0, 0), 7);
        assert_eq!(visual_square(Orientation::Black, 7, 7), 56);
        assert_eq!(algebraic(12), "e2");
    }
    #[test]
    fn original_geometry_and_contrast_outline_are_separate() {
        for svg in PIECES {
            let text = std::str::from_utf8(svg).unwrap();
            let lf = text.replace("\r\n", "\n");
            let crlf = lf.replace('\n', "\r\n");
            for original in [text, lf.as_str(), crlf.as_str()] {
                let changed = high_contrast_svg(original.as_bytes());
                let changed = std::str::from_utf8(&changed).unwrap();
                let edges = original.matches("class=\"edge\"/>").count();
                assert!(edges > 0);
                assert_eq!(changed.matches("class=\"edge\"/>").count(), edges);
                assert_eq!(changed.matches("class=\"halo\"/>").count(), edges);
                let mut recovered = String::new();
                for segment in changed.split_inclusive("/>") {
                    if segment.ends_with("class=\"halo\"/>") {
                        recovered.push_str(&segment[..segment.rfind('<').unwrap()]);
                    } else {
                        recovered.push_str(segment);
                    }
                }
                assert_eq!(recovered.replacen(super::HALO_STYLE, "", 1), original);
            }
        }
    }

    #[test]
    fn device_raster_quantizes_and_stays_bounded() {
        assert_eq!(super::piece_device_side(80., 1.), 73);
        assert_eq!(super::piece_device_side(80., 2.), 146);
        assert_eq!(super::piece_device_side(80., 1.25), 91);
        assert_eq!(super::piece_device_side(1., 1.), 1);
        assert_eq!(super::piece_device_side(256., 8.), 1024);
    }

    #[test]
    fn live_status_is_single_and_preserves_action() {
        assert_eq!(
            super::status_text("Ready", "White to move"),
            "White to move"
        );
        assert_eq!(
            super::status_text("Illegal move", "Black to move"),
            "Illegal move · Black to move"
        );
    }
}
