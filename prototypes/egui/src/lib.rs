//! Experimental native egui board presentation, not a production API.
//! All chess state, rules and legal move encoding belong to the shared model.
#![forbid(unsafe_code)]
use egui::{
    Color32, Context, EventFilter, Id, Key, Modifiers, Pos2, Rect, Role as AxRole, Sense, Stroke,
    StrokeKind, Ui, UiBuilder, Vec2, WidgetInfo,
    accesskit::{Action, Live},
};
use gigaboard_rs::{BoardAction, BoardModel, Color, Orientation, PieceView, Promotion, Role};
#[path = "../../shared/piece_art.rs"]
mod piece_art;

/// Shared visual status size in logical points, also used for host allocation.
pub const STATUS_FONT_SIZE: f32 = 16.0;

/// Presentation colors, independently configurable without changing chess state.
#[derive(Clone, Copy)]
pub struct Palette {
    pub light: Color32,
    pub dark: Color32,
    pub last: Color32,
    pub selection: Color32,
    pub destination: Color32,
    pub capture: Color32,
    pub coordinate_light: Color32,
    pub coordinate_dark: Color32,
    pub focus: Color32,
    pub high_contrast: bool,
}
impl Default for Palette {
    fn default() -> Self {
        Self {
            light: Color32::from_rgb(238, 238, 210),
            dark: Color32::from_rgb(118, 150, 86),
            last: Color32::from_rgba_unmultiplied(255, 255, 51, 115),
            selection: Color32::from_rgba_unmultiplied(255, 255, 51, 140),
            destination: Color32::from_rgb(35, 59, 25),
            capture: Color32::from_rgb(35, 59, 25),
            coordinate_light: Color32::from_rgb(35, 59, 25),
            coordinate_dark: Color32::from_rgb(238, 238, 210),
            focus: Color32::from_rgb(17, 81, 177),
            high_contrast: false,
        }
    }
}
impl Palette {
    pub fn high_contrast() -> Self {
        Self {
            light: Color32::WHITE,
            dark: Color32::BLACK,
            last: color32(piece_art::LAST_COLOR),
            selection: color32(piece_art::SELECTION_COLOR),
            destination: Color32::from_rgb(12, 38, 50),
            capture: Color32::from_rgb(172, 15, 15),
            coordinate_light: Color32::BLACK,
            coordinate_dark: Color32::WHITE,
            focus: Color32::from_rgb(20, 45, 160),
            high_contrast: true,
        }
    }
}

/// One independent board widget instance. The host owns its model.
pub struct BoardWidget {
    id: Id,
    pub palette: Palette,
    drag: Option<u8>,
    promotion: Option<(u8, u8)>,
    promotion_focus_pending: bool,
    // Bounded confirmation of a real keyboard-focus handoff.
    restore_focus: u8,
    navigation_active: bool,
    promotion_return_nav: bool,
    pub status: String,
    pub action_count: u64,
    pub last_action: Option<BoardAction>,
}
impl BoardWidget {
    pub fn new(id: impl std::hash::Hash + std::fmt::Debug) -> Self {
        Self {
            id: Id::unique(id),
            palette: Palette::default(),
            drag: None,
            promotion: None,
            promotion_focus_pending: false,
            restore_focus: 0,
            navigation_active: false,
            promotion_return_nav: false,
            status: "Board ready".into(),
            action_count: 0,
            last_action: None,
        }
    }
    /// Host replay shortcuts are owned only after explicit keyboard/AT board
    /// entry, or while a promotion modal is active. Pointer play alone never
    /// enters navigation mode.
    pub fn blocks_host_replay_shortcuts(&self) -> bool {
        self.navigation_active || self.promotion.is_some()
    }

    /// True only while the user has explicitly entered board navigation.
    pub fn navigation_active(&self) -> bool {
        self.navigation_active
    }

    fn leave_navigation(&mut self, ctx: &Context, square: u8) {
        self.navigation_active = false;
        self.restore_focus = 0;
        ctx.memory_mut(|m| m.surrender_focus(self.cell_id(square)));
    }

    fn schedule_focus_restore(&mut self, keyboard: bool) {
        self.restore_focus = if keyboard { 3 } else { 0 };
    }

    fn cell_id(&self, square: u8) -> Id {
        self.id.with(("square", square))
    }
    fn record(
        &mut self,
        result: Result<BoardAction, gigaboard_rs::ModelError>,
        model: &BoardModel,
    ) {
        self.action_count += 1;
        match result {
            Ok(action) => {
                self.last_action = Some(action);
                self.status = match action {
                    BoardAction::Selected(square) => {
                        format!("Selected {}", model.square_label(square))
                    }
                    BoardAction::Deselected => "Selection cleared".into(),
                    BoardAction::Moved { from, to, .. } => {
                        format!("Played {} to {}.", square_name(from), square_name(to))
                    }
                    BoardAction::PromotionRequired { from, to } => {
                        self.promotion = Some((from, to));
                        self.promotion_focus_pending = true;
                        self.promotion_return_nav = self.navigation_active;
                        "Choose a promotion piece".into()
                    }
                    BoardAction::Rejected => "Illegal move. Position unchanged.".into(),
                    BoardAction::Unchanged => "Position unchanged.".into(),
                };
            }
            Err(error) => {
                self.last_action = None;
                self.status = format!("Board action failed: {error}");
            }
        }
    }

    /// Paint and interact with a square board, including stable semantic grid cells.
    /// The board size is in logical points; actual renderer presentation latency
    /// is deliberately not inferred from this method's return time.
    pub fn show(&mut self, ui: &mut Ui, model: &mut BoardModel, side: f32) {
        let side = side.max(32.0);
        let (_, rect) = ui.allocate_space(Vec2::splat(side));
        let square_size = side / 8.0;
        let mut grid = ui.new_child(
            UiBuilder::new()
                .scope_id(self.id)
                .max_rect(rect)
                .accessibility_role(AxRole::Grid)
                .accessibility_label("Chessboard"),
        );
        grid.ctx().accesskit_node_builder(grid.unique_id(), |node| {
            node.set_row_count(8);
            node.set_column_count(8);
        });
        let orient = model.orientation();
        let focus_id = self.cell_id(model.focused_square());
        let keyboard_active = grid.ctx().memory(|m| m.has_focus(focus_id));
        let (layer_allowed, previous_modal) = grid
            .ctx()
            .memory(|m| (m.allows_interaction(grid.layer_id()), m.top_modal_layer()));
        let mut restore_attempted = false;
        if self.promotion.is_none() && self.restore_focus > 0 {
            // Modal::show sets a layer that remains active through the
            // following pass (egui 0.38.1 Memory::end_pass). A premature
            // request_focus is immediately cleared by create_widget on
            // the still-blocked board. Only defer for our own just-closed
            // modal; never steal focus from another host modal or user input.
            let own_modal = egui::Modal::default_area(self.id.with("promotion")).layer();
            let new_intent = grid.ctx().input(|i| {
                !i.focused
                    || i.pointer.any_pressed()
                    || i.key_pressed(Key::Tab)
                    || i.key_pressed(Key::Escape)
                    || i.events.iter().any(|event| matches!(
                        event,
                        egui::Event::AccessKitActionRequest(request) if request.action == Action::Focus
                    ))
            });
            if new_intent || (!layer_allowed && previous_modal != Some(own_modal)) {
                self.leave_navigation(grid.ctx(), model.focused_square());
            } else {
                self.restore_focus -= 1;
                if layer_allowed {
                    grid.ctx().memory_mut(|m| m.request_focus(focus_id));
                    restore_attempted = true;
                } else if self.restore_focus > 0 {
                    grid.ctx().request_repaint();
                } else {
                    self.leave_navigation(grid.ctx(), model.focused_square());
                }
            }
        }
        if self.promotion.is_none()
            && !keyboard_active
            && self.restore_focus == 0
            && !restore_attempted
        {
            self.navigation_active = false;
        }
        if self.promotion.is_none()
            && self.navigation_active
            && layer_allowed
            && (keyboard_active || restore_attempted)
        {
            grid.ctx().memory_mut(|m| {
                m.set_focus_lock_filter(
                    focus_id,
                    EventFilter {
                        horizontal_arrows: true,
                        vertical_arrows: true,
                        escape: true,
                        tab: false,
                    },
                )
            });
            let direction = [
                (Key::ArrowLeft, -1, 0),
                (Key::ArrowRight, 1, 0),
                (Key::ArrowUp, 0, -1),
                (Key::ArrowDown, 0, 1),
            ]
            .into_iter()
            .find_map(|(key, x, y)| {
                grid.ctx()
                    .input_mut(|input| input.consume_key(Modifiers::NONE, key))
                    .then_some((x, y))
            });
            if let Some((x, y)) = direction {
                self.navigation_active = true;
                let square = model.focus_step(x, y);
                grid.ctx()
                    .memory_mut(|m| m.request_focus(self.cell_id(square)));
                grid.ctx().request_repaint();
            }
            if grid
                .ctx()
                .input_mut(|input| input.consume_key(Modifiers::NONE, Key::Escape))
            {
                model.cancel_selection();
                self.drag = None;
                self.status = "Board navigation exited".into();
                self.navigation_active = false;
                grid.ctx()
                    .memory_mut(|m| m.surrender_focus(self.cell_id(model.focused_square())));
            }
        }

        let selected = model.selected_square();
        let targets = model.legal_targets();
        let last = model.last_move();
        let pending = self.promotion.is_some();
        let mut action = None;
        let mut drag_started = None;
        let mut drag_ended = None;
        for row in 0..8_u8 {
            let row_rect = Rect::from_min_size(
                rect.min + Vec2::new(0.0, row as f32 * square_size),
                Vec2::new(side, square_size),
            );
            let cells = grid.new_child(
                UiBuilder::new()
                    .id_salt(("row", row))
                    .max_rect(row_rect)
                    .accessibility_role(AxRole::Row),
            );
            cells
                .ctx()
                .accesskit_node_builder(cells.unique_id(), |node| node.set_row_index(row as usize));
            for col in 0..8_u8 {
                let sq = square_at_display(col, row, orient);
                let cell = Rect::from_min_size(
                    rect.min + Vec2::new(col as f32 * square_size, row as f32 * square_size),
                    Vec2::splat(square_size),
                );
                let id = self.cell_id(sq);
                // Non-current cells remain click/drag/AT-action targets but do not
                // enter egui's keyboard Tab order. Focus requests from AT are
                // handled explicitly below, without moving a piece.
                let mut sense = Sense::CLICK | Sense::DRAG;
                if sq == model.focused_square() {
                    sense |= Sense::FOCUSABLE;
                }
                if pending {
                    sense = Sense::hover();
                }
                let response = cells.interact(cell, id, sense);
                let label = model.square_label(sq);
                response.widget_info(|| WidgetInfo::labeled(AxRole::GridCell, !pending, &label));
                cells.ctx().accesskit_node_builder(id, |node| {
                    node.set_row_index(row as usize);
                    node.set_column_index(col as usize);
                    node.set_selected(selected == Some(sq));
                    if !pending {
                        // Focus is exposed to assistive technology separately from
                        // the one focusable tab stop in egui's internal traversal.
                        node.add_action(Action::Focus);
                    } else {
                        node.set_disabled();
                    }
                });
                if !pending
                    && cells
                        .ctx()
                        .input(|i| i.has_accesskit_action_request(id, Action::Focus))
                {
                    let _ = model.focus_square(sq);
                    self.navigation_active = true;
                    cells.ctx().memory_mut(|m| m.request_focus(id));
                    cells.ctx().request_repaint();
                }
                let is_dark = (sq % 8 + sq / 8).is_multiple_of(2);
                let painter = cells.painter();
                painter.rect_filled(
                    cell,
                    0.0,
                    if is_dark {
                        self.palette.dark
                    } else {
                        self.palette.light
                    },
                );
                let is_last = last.is_some_and(|(from, to)| sq == from || sq == to);
                let is_selected = selected == Some(sq);
                if is_last && !self.palette.high_contrast {
                    painter.rect_filled(cell, 0.0, self.palette.last);
                }
                if is_selected && !self.palette.high_contrast {
                    painter.rect_filled(cell, 0.0, self.palette.selection);
                }
                if self.drag != Some(sq)
                    && let Some(piece) = model.piece_at(sq)
                {
                    paint_piece(
                        &cells,
                        cell.shrink(square_size * 0.025),
                        piece,
                        self.palette.high_contrast,
                        is_dark,
                        false,
                    );
                }
                if targets.contains(&sq) {
                    if model.piece_at(sq).is_some() {
                        // Place capture indicators above the piece so the
                        // outline never disappears behind its silhouette.
                        painter.circle_stroke(
                            cell.center(),
                            square_size * 0.44,
                            Stroke::new((square_size * 0.09).max(2.0), Color32::WHITE),
                        );
                        painter.circle_stroke(
                            cell.center(),
                            square_size * 0.44,
                            Stroke::new((square_size * 0.045).max(1.0), self.palette.capture),
                        );
                    } else {
                        painter.circle_filled(cell.center(), square_size * 0.16, Color32::WHITE);
                        painter.circle_filled(
                            cell.center(),
                            square_size * 0.13,
                            self.palette.destination,
                        );
                    }
                }
                if is_last && self.palette.high_contrast {
                    paint_last_markers(painter, cell, square_size, self.palette.last);
                }
                // Selection owns an inset solid border independently of fill;
                // keyboard focus below is a separate double outline.
                if is_selected {
                    let inset = cell.shrink(square_size * 0.10);
                    if self.palette.high_contrast {
                        let width = (square_size * 0.06).clamp(3., 6.);
                        painter.rect_stroke(
                            inset,
                            0.0,
                            Stroke::new(width, Color32::BLACK),
                            StrokeKind::Inside,
                        );
                        painter.rect_stroke(
                            inset.shrink(1.),
                            0.0,
                            Stroke::new((width - 2.).max(1.), self.palette.selection),
                            StrokeKind::Inside,
                        );
                    } else {
                        painter.rect_stroke(
                            inset,
                            0.0,
                            Stroke::new((square_size * 0.045).max(2.), Color32::BLACK),
                            StrokeKind::Inside,
                        );
                    }
                }
                // Focus marker only while keyboard/accessibility focus is actually
                // on the board; last move and selection are distinct overlays.
                if matches!(
                    response.focused_via(),
                    Some(egui::FocusDirection::Next | egui::FocusDirection::Previous)
                ) {
                    self.navigation_active = true;
                }
                if response.has_focus() && self.navigation_active {
                    painter.rect_stroke(
                        cell.shrink(1.0),
                        0.0,
                        Stroke::new((square_size * 0.055).max(2.0), Color32::WHITE),
                        StrokeKind::Inside,
                    );
                    painter.rect_stroke(
                        cell.shrink(3.0),
                        0.0,
                        Stroke::new((square_size * 0.04).max(2.0), self.palette.focus),
                        StrokeKind::Inside,
                    );
                }
                if response.has_focus() && self.navigation_active {
                    cells.ctx().memory_mut(|m| {
                        m.set_focus_lock_filter(
                            id,
                            EventFilter {
                                horizontal_arrows: true,
                                vertical_arrows: true,
                                escape: true,
                                tab: false,
                            },
                        )
                    });
                }
                if !pending
                    && response.drag_started()
                    && model
                        .piece_at(sq)
                        .is_some_and(|p| p.color == model.side_to_move())
                {
                    self.leave_navigation(cells.ctx(), model.focused_square());
                    cells.ctx().memory_mut(|m| m.surrender_focus(id));
                    drag_started = Some(sq);
                }
                if !pending && response.drag_stopped() && self.drag == Some(sq) {
                    drag_ended = Some((sq, response.interact_pointer_pos()));
                } else if !pending && response.clicked() && self.drag.is_none() {
                    action = Some((
                        sq,
                        cells.ctx().input(|i| {
                            i.key_pressed(Key::Enter)
                                || i.key_pressed(Key::Space)
                                || i.has_accesskit_action_request(id, Action::Click)
                        }),
                    ));
                }
            }
        }
        if restore_attempted {
            let id = self.cell_id(model.focused_square());
            let confirmed = grid.ctx().input(|i| i.focused)
                && grid
                    .ctx()
                    .memory(|m| m.has_focus(id) && m.allows_interaction(grid.layer_id()));
            if confirmed {
                self.restore_focus = 0;
            } else if self.restore_focus > 0 {
                grid.ctx().request_repaint();
            } else {
                self.leave_navigation(grid.ctx(), model.focused_square());
            }
        }
        // No board mutation during the draw traversal; one accepted intent per
        // event, and a repaint after state changes.
        if let Some(sq) = drag_started {
            if model.selected_square() != Some(sq) {
                let result = model.select_square(sq);
                self.record(result, model);
            }
            self.drag = Some(sq);
            grid.ctx().request_repaint();
        }
        if let Some((from, released_at)) = drag_ended {
            self.drag = None;
            let pointer = released_at.or_else(|| grid.ctx().input(|i| i.pointer.interact_pos()));
            if let Some(to) = pointer.and_then(|p| display_hit(p, rect, orient)) {
                let result = model.attempt_move(from, to, None);
                self.record(result, model);
                let _ = model.focus_square(to);
            } else {
                model.cancel_selection();
                self.status = "Move cancelled outside the board".into();
            }
            self.leave_navigation(grid.ctx(), model.focused_square());
            grid.ctx().request_repaint();
        } else if let Some((sq, keyboard)) = action {
            // Enter/Space generated by egui is accepted only in explicit nav mode.
            // An AT click itself is explicit entry, unlike pointer input.
            let at = grid
                .ctx()
                .input(|i| i.has_accesskit_action_request(self.cell_id(sq), Action::Click));
            if !keyboard || self.navigation_active || at {
                let previous_focus = model.focused_square();
                if keyboard {
                    self.navigation_active = true;
                } else {
                    self.leave_navigation(grid.ctx(), previous_focus);
                    grid.ctx()
                        .memory_mut(|m| m.surrender_focus(self.cell_id(sq)));
                }
                let result = model.select_square(sq);
                self.record(result, model);
                self.schedule_focus_restore(keyboard);
                grid.ctx().request_repaint();
            }
        }
        if let Some(sq) = self.drag
            && let (Some(piece), Some(pointer)) = (
                model.piece_at(sq),
                grid.ctx().input(|i| i.pointer.interact_pos()),
            )
        {
            paint_piece(
                &grid,
                Rect::from_center_size(pointer, Vec2::splat(square_size)),
                piece,
                self.palette.high_contrast,
                true,
                true,
            );
        }
        // Coordinate labels are decorative (each cell already has its full
        // coordinate and occupant in the accessible name).
        for col in 0..8_u8 {
            let sq = square_at_display(col, 7, orient);
            paint_coordinate(
                &grid,
                rect.left_bottom() + Vec2::new((col as f32 + 0.96) * square_size, -2.0),
                egui::Align2::RIGHT_BOTTOM,
                char::from(b'a' + sq % 8),
                square_size,
                (sq % 8 + sq / 8).is_multiple_of(2),
                self.palette,
            );
        }
        for row in 0..8_u8 {
            let sq = square_at_display(0, row, orient);
            paint_coordinate(
                &grid,
                rect.left_top() + Vec2::new(2.0, row as f32 * square_size + 2.0),
                egui::Align2::LEFT_TOP,
                char::from(b'1' + sq / 8),
                square_size,
                (sq % 8 + sq / 8).is_multiple_of(2),
                self.palette,
            );
        }
        self.show_promotion(ui.ctx(), model);
    }

    fn show_promotion(&mut self, ctx: &Context, model: &mut BoardModel) {
        let Some((from, to)) = self.promotion else {
            return;
        };
        let mut chosen = None;
        let take_focus = std::mem::take(&mut self.promotion_focus_pending);
        let mut cancel = false;
        // A modal blocks pointer and keyboard navigation to the underlying board.
        egui::Modal::new(self.id.with("promotion")).show(ctx, |ui| {
            ui.heading("Promote pawn");
            ui.horizontal_wrapped(|ui| {
                for (role, name) in [
                    (Promotion::Queen, "Queen"),
                    (Promotion::Rook, "Rook"),
                    (Promotion::Bishop, "Bishop"),
                    (Promotion::Knight, "Knight"),
                ] {
                    let response = ui.add_sized([88.0, 44.0], egui::Button::new(name));
                    if take_focus && role == Promotion::Queen {
                        response.request_focus();
                    }
                    if response.clicked() {
                        chosen = Some(role);
                    }
                }
            });
            cancel = ui
                .add_sized([88.0, 44.0], egui::Button::new("Cancel"))
                .clicked();
        });
        cancel |= ctx.input_mut(|i| i.consume_key(Modifiers::NONE, Key::Escape));
        if cancel {
            self.promotion = None;
            model.cancel_selection();
            // Cancellation returns to the originating pawn, matching the
            // unchanged position and the native GPUI comparison contract.
            let _ = model.focus_square(from);
            self.navigation_active = self.promotion_return_nav;
            self.schedule_focus_restore(self.promotion_return_nav);
            self.status = "Promotion cancelled".into();
            ctx.request_repaint();
        } else if let Some(role) = chosen {
            self.promotion = None;
            let result = model.attempt_move(from, to, Some(role));
            self.record(result, model);
            self.navigation_active = self.promotion_return_nav;
            self.schedule_focus_restore(self.promotion_return_nav);
            ctx.request_repaint();
        }
    }

    /// The host may measure this exact text before allocating the board.
    pub fn status_text(&self, model: &BoardModel) -> String {
        let side = if model.side_to_move() == Color::White {
            "White"
        } else {
            "Black"
        };
        format!("{} • {side} to move", self.status)
    }
    /// Short visible idle/orientation status; the complete event string remains
    /// the accessible live status through `show_status`.
    pub fn visible_status_text(&self, model: &BoardModel) -> String {
        if matches!(
            self.status.as_str(),
            "Board ready" | "White orientation" | "Black orientation"
        ) {
            let side = if model.side_to_move() == Color::White {
                "White"
            } else {
                "Black"
            };
            format!("{side} to move")
        } else {
            self.status_text(model)
        }
    }
    /// Explicit status node for accepted/rejected actions, not per-frame chatter.
    pub fn show_status(&self, ui: &mut Ui, model: &BoardModel) {
        // Side-to-move comes from the authoritative current model.
        let text = self.status_text(model);
        let response = ui.add(
            egui::Label::new(
                egui::RichText::new(self.visible_status_text(model))
                    .size(STATUS_FONT_SIZE)
                    .strong(),
            )
            .sense(Sense::hover()),
        );
        ui.ctx().accesskit_node_builder(response.id, |node| {
            node.set_role(AxRole::Status);
            node.set_label(text.clone());
            node.set_live(Live::Polite);
            node.set_live_atomic();
        });
    }
}

pub fn square_at_display(col: u8, row: u8, orientation: Orientation) -> u8 {
    match orientation {
        Orientation::White => (7 - row) * 8 + col,
        Orientation::Black => row * 8 + (7 - col),
    }
}
pub fn display_hit(p: Pos2, rect: Rect, orientation: Orientation) -> Option<u8> {
    // Exclude bottom/right boundary (which belongs outside the board).
    if p.x < rect.left() || p.y < rect.top() || p.x >= rect.right() || p.y >= rect.bottom() {
        return None;
    }
    let col = ((p.x - rect.left()) * 8.0 / rect.width()) as u8;
    let row = ((p.y - rect.top()) * 8.0 / rect.height()) as u8;
    (col < 8 && row < 8).then(|| square_at_display(col, row, orientation))
}
fn square_name(sq: u8) -> String {
    format!("{}{}", char::from(b'A' + sq % 8), char::from(b'1' + sq / 8))
}
fn paint_coordinate(
    ui: &Ui,
    anchor: Pos2,
    align: egui::Align2,
    label: char,
    side: f32,
    dark: bool,
    palette: Palette,
) {
    // Solid corner contrast stays readable over highlights and SVG silhouettes.
    let (foreground, background) = if dark {
        (
            palette.coordinate_dark,
            if palette.high_contrast {
                Color32::BLACK
            } else {
                Color32::from_rgb(35, 59, 25)
            },
        )
    } else {
        (palette.coordinate_light, palette.light)
    };
    let painter = ui.painter();
    let galley = painter.layout_no_wrap(
        label.to_string(),
        egui::FontId::proportional((side * 0.22).clamp(9.0, 17.0)),
        foreground,
    );
    let rect = align.anchor_size(anchor, galley.size());
    painter.rect_filled(rect, 1.5, background);
    painter.galley(rect.min, galley, foreground);
}
fn color32(color: [u8; 3]) -> Color32 {
    Color32::from_rgb(color[0], color[1], color[2])
}

fn paint_last_markers(painter: &egui::Painter, cell: Rect, side: f32, color: Color32) {
    let (length, thickness, inset) = piece_art::corner_extent(side);
    for (corner, dx, dy) in [
        (cell.right_top() + Vec2::new(-inset, inset), -length, length),
        (
            cell.left_bottom() + Vec2::new(inset, -inset),
            length,
            -length,
        ),
    ] {
        // Paint both arms with a black backing first, then gold, so their
        // shared junction is uninterrupted and visible on either tile.
        for (width, ink) in [
            (thickness, Color32::BLACK),
            ((thickness - 2.).max(1.), color),
        ] {
            painter.line_segment(
                [corner, corner + Vec2::new(dx, 0.)],
                Stroke::new(width, ink),
            );
            painter.line_segment(
                [corner, corner + Vec2::new(0., dy)],
                Stroke::new(width, ink),
            );
        }
    }
}

fn paint_piece(
    ui: &Ui,
    rect: Rect,
    piece: PieceView,
    high_contrast: bool,
    on_dark: bool,
    floating: bool,
) {
    macro_rules! asset {
        ($name:literal) => {{
            const ORIGINAL: &[u8] = include_bytes!(concat!("../../../assets/pieces/", $name));
            if high_contrast {
                static FLAT: std::sync::OnceLock<Vec<u8>> = std::sync::OnceLock::new();
                static DARK: std::sync::OnceLock<Vec<u8>> = std::sync::OnceLock::new();
                static FLOATING: std::sync::OnceLock<Vec<u8>> = std::sync::OnceLock::new();
                let black = piece.color == Color::Black;
                if floating && !black {
                    let bytes = FLOATING.get_or_init(|| piece_art::floating_svg(ORIGINAL, false));
                    (
                        concat!("bytes://gigaboard/monochrome-floating/", $name),
                        bytes.as_slice(),
                    )
                } else if on_dark || floating {
                    let bytes =
                        DARK.get_or_init(|| piece_art::monochrome_svg(ORIGINAL, black, true));
                    (
                        concat!("bytes://gigaboard/monochrome-dark/", $name),
                        bytes.as_slice(),
                    )
                } else {
                    let bytes =
                        FLAT.get_or_init(|| piece_art::monochrome_svg(ORIGINAL, black, false));
                    (
                        concat!("bytes://gigaboard/monochrome/", $name),
                        bytes.as_slice(),
                    )
                }
            } else {
                (concat!("bytes://gigaboard/", $name), ORIGINAL)
            }
        }};
    }
    let (uri, bytes) = match (piece.color, piece.role) {
        (Color::White, Role::King) => asset!("wK.svg"),
        (Color::White, Role::Queen) => asset!("wQ.svg"),
        (Color::White, Role::Rook) => asset!("wR.svg"),
        (Color::White, Role::Bishop) => asset!("wB.svg"),
        (Color::White, Role::Knight) => asset!("wN.svg"),
        (Color::White, Role::Pawn) => asset!("wP.svg"),
        (Color::Black, Role::King) => asset!("bK.svg"),
        (Color::Black, Role::Queen) => asset!("bQ.svg"),
        (Color::Black, Role::Rook) => asset!("bR.svg"),
        (Color::Black, Role::Bishop) => asset!("bB.svg"),
        (Color::Black, Role::Knight) => asset!("bN.svg"),
        (Color::Black, Role::Pawn) => asset!("bP.svg"),
    };
    egui::Image::from_bytes(uri, bytes)
        .fit_to_exact_size(rect.size())
        .paint_at(ui, rect);
}
#[cfg(test)]
mod presentation_tests {
    use super::*;
    #[test]
    fn contrast_palette_has_true_black_white_tiles() {
        let p = Palette::high_contrast();
        assert_eq!(p.light, Color32::WHITE);
        assert_eq!(p.dark, Color32::BLACK);
        assert_ne!(p.focus, p.selection);
        assert!(p.high_contrast);
        assert!(!Palette::default().high_contrast);
    }
    #[test]
    fn short_visible_status_keeps_full_semantic_event() {
        let model = BoardModel::startpos();
        let mut widget = BoardWidget::new("status-test");
        assert_eq!(widget.visible_status_text(&model), "White to move");
        assert_eq!(widget.status_text(&model), "Board ready • White to move");
        widget.status = "Black orientation".into();
        assert_eq!(widget.visible_status_text(&model), "White to move");
        assert_eq!(
            widget.status_text(&model),
            "Black orientation • White to move"
        );
        widget.status = "Illegal move. Position unchanged.".into();
        assert_eq!(
            widget.visible_status_text(&model),
            widget.status_text(&model)
        );
    }
}
