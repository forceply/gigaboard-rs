use egui::{Key, Pos2, Rect, Role, Vec2};
use egui_kittest::{Harness, kittest::Queryable};
use gigaboard_egui_prototype::{BoardWidget, display_hit, square_at_display};
use gigaboard_rs::{BoardAction, BoardModel, Orientation, Promotion};

struct TestState {
    model: BoardModel,
    widget: BoardWidget,
    host_replay_right: u32,
}
fn harness(model: BoardModel) -> Harness<'static, TestState> {
    Harness::builder()
        .with_size(Vec2::new(540.0, 620.0))
        .with_context_setup(|ctx| {
            egui_extras::install_image_loaders(ctx);
            ctx.enable_accesskit();
        })
        .build_ui_state(
            |ui, state| {
                let _ = ui.button("Before board");
                state.widget.show(ui, &mut state.model, 480.0);
                state.widget.show_status(ui, &state.model);
                if !state.widget.blocks_host_replay_shortcuts()
                    && ui.input_mut(|i| i.consume_key(egui::Modifiers::NONE, Key::ArrowRight))
                {
                    state.host_replay_right += 1;
                }
                let _ = ui.button("After board");
            },
            TestState {
                model,
                widget: BoardWidget::new("test"),
                host_replay_right: 0,
            },
        )
}

#[test]
fn coordinate_bijection_both_orientations() {
    let rect = Rect::from_min_size(Pos2::new(12.0, 20.0), Vec2::splat(320.0));
    for orientation in [Orientation::White, Orientation::Black] {
        let mut seen = [false; 64];
        for row in 0..8_u8 {
            for col in 0..8_u8 {
                let sq = square_at_display(col, row, orientation);
                assert!(!seen[sq as usize]);
                seen[sq as usize] = true;
                let p = rect.min + Vec2::new((col as f32 + 0.5) * 40.0, (row as f32 + 0.5) * 40.0);
                assert_eq!(display_hit(p, rect, orientation), Some(sq));
            }
        }
        assert!(seen.into_iter().all(|x| x));
        assert_eq!(display_hit(rect.max, rect, orientation), None);
    }
}

#[test]
fn accessible_grid_roving_focus_keyboard_and_legal_move() {
    let mut h = harness(BoardModel::startpos());
    h.run();
    let _grid = h.get_by_role_and_label(Role::Grid, "Chessboard");
    for sq in 0..64_u8 {
        let label = h.state().model.square_label(sq);
        let _ = h.get_by_role_and_label(Role::GridCell, &label);
    }
    h.get_by_role_and_label(Role::GridCell, "E2 white pawn")
        .focus();
    h.run();
    assert_eq!(h.state().model.focused_square(), 12);
    assert!(h.get_by_label("E2 white pawn").is_focused());
    h.key_press(Key::Enter);
    h.run();
    assert_eq!(h.state().model.selected_square(), Some(12));
    h.key_press(Key::ArrowUp);
    h.run();
    assert_eq!(h.state().model.focused_square(), 20);
    h.key_press(Key::ArrowUp);
    h.run();
    assert_eq!(h.state().model.focused_square(), 28);
    h.key_press(Key::Enter);
    h.run();
    let mut expected = BoardModel::startpos();
    let action = expected.attempt_move(12, 28, None).unwrap();
    assert_eq!(
        h.state().model.board96().unwrap(),
        expected.board96().unwrap()
    );
    assert_eq!(h.state().widget.last_action, Some(action));
    assert!(matches!(action, BoardAction::Moved { .. }));
    assert!(h.get_by_label("E4 white pawn").is_focused());
    h.key_press(Key::Tab);
    h.run();
    assert!(
        h.get_by_label("After board").is_focused(),
        "Tab must leave the board, not visit another square"
    );
    h.state_mut().model.flip();
    h.run();
    h.get_by_label("E4 white pawn").focus();
    h.run();
    h.key_press(Key::ArrowRight);
    h.run();
    assert_eq!(h.state().model.focused_square(), 27);
    h.key_press(Key::Escape);
    h.run();
    assert!(!h.get_by_label("D4 empty").is_focused());
}

#[test]
fn pointer_click_drag_and_rejection() {
    let mut h = harness(BoardModel::startpos());
    let before = h.state().model.board96().unwrap();
    h.get_by_label("E2 white pawn").click();
    h.run();
    h.get_by_label("E5 empty").click();
    h.run();
    assert_eq!(h.state().model.board96().unwrap(), before);
    h.get_by_label("E4 empty").click();
    h.run();
    let mut expected = BoardModel::startpos();
    expected.attempt_move(12, 28, None).unwrap();
    assert_eq!(
        h.state().model.board96().unwrap(),
        expected.board96().unwrap()
    );
    let from = h.get_by_label("E7 black pawn").rect().center();
    let to = h.get_by_label("E5 empty").rect().center();
    h.hover_at(from);
    h.run();
    h.drag_at(from);
    h.run();
    h.hover_at(to);
    h.run();
    h.drop_at(to);
    h.run();
    expected.attempt_move(52, 36, None).unwrap();
    assert_eq!(
        h.state().model.board96().unwrap(),
        expected.board96().unwrap()
    );
}

#[test]
fn promotion_dialog_and_at_activation() {
    let fen = "7k/P7/8/8/8/8/8/7K w - - 0 1";
    let mut h = harness(BoardModel::from_fen(fen).unwrap());
    let before = h.state().model.board96().unwrap();
    h.get_by_label("A7 white pawn").click_accesskit();
    h.run();
    h.get_by_label("A8 empty").click_accesskit();
    h.run();
    assert_eq!(h.state().model.board96().unwrap(), before);
    assert!(h.get_by_role_and_label(Role::Button, "Queen").is_focused());
    h.get_by_role_and_label(Role::Button, "Knight")
        .click_accesskit();
    h.run();
    let mut expected = BoardModel::from_fen(fen).unwrap();
    expected
        .attempt_move(48, 56, Some(Promotion::Knight))
        .unwrap();
    assert_eq!(
        h.state().model.board96().unwrap(),
        expected.board96().unwrap()
    );
    assert_eq!(h.state().model.square_label(56), "A8 white knight");
}

#[test]
fn promotion_keyboard_cancel_and_confirm_restore_real_focus() {
    let fen = "7k/P7/8/8/8/8/8/7K w - - 0 1";
    let mut h = harness(BoardModel::from_fen(fen).unwrap());
    let before = h.state().model.board96().unwrap();
    h.get_by_label("A7 white pawn").focus();
    h.run();
    h.key_press(Key::Enter);
    h.run();
    h.key_press(Key::ArrowUp);
    h.run();
    h.key_press(Key::Enter);
    h.run();
    assert!(h.get_by_role_and_label(Role::Button, "Queen").is_focused());
    h.key_press(Key::Escape);
    h.run();
    assert_eq!(h.state().model.board96().unwrap(), before);
    assert_eq!(h.state().model.selected_square(), None);
    assert_eq!(h.state().model.focused_square(), 48);
    assert!(h.state().widget.navigation_active());
    assert!(h.get_by_label("A7 white pawn").is_focused());
    h.key_press(Key::Enter);
    h.run();
    h.key_press(Key::ArrowUp);
    h.run();
    h.key_press(Key::Enter);
    h.run();
    assert!(h.get_by_role_and_label(Role::Button, "Queen").is_focused());
    h.get_by_role_and_label(Role::Button, "Queen")
        .click_accesskit();
    h.run();
    let mut expected = BoardModel::from_fen(fen).unwrap();
    expected
        .attempt_move(48, 56, Some(Promotion::Queen))
        .unwrap();
    assert_eq!(
        h.state().model.board96().unwrap(),
        expected.board96().unwrap()
    );
    assert!(h.state().widget.navigation_active());
    assert!(h.get_by_label("A8 white queen").is_focused());
}

#[test]
fn pointer_promotion_cancel_does_not_enter_keyboard_navigation() {
    let fen = "7k/P7/8/8/8/8/8/7K w - - 0 1";
    let mut h = harness(BoardModel::from_fen(fen).unwrap());
    let before = h.state().model.board96().unwrap();
    h.get_by_label("A7 white pawn").click();
    h.run();
    h.get_by_label("A8 empty").click();
    h.run();
    assert!(h.get_by_role_and_label(Role::Button, "Queen").is_focused());
    h.key_press(Key::Escape);
    h.run();
    assert_eq!(h.state().model.board96().unwrap(), before);
    assert!(!h.state().widget.navigation_active());
    assert!(!h.state().widget.blocks_host_replay_shortcuts());
}

#[test]
fn pointer_play_does_not_take_host_replay_arrows() {
    let mut h = harness(BoardModel::startpos());
    h.get_by_label("E2 white pawn").click();
    h.run();
    assert!(!h.state().widget.blocks_host_replay_shortcuts());
    let focused = h.state().model.focused_square();
    h.key_press(Key::ArrowRight);
    h.run();
    assert_eq!(h.state().host_replay_right, 1);
    assert_eq!(h.state().model.focused_square(), focused);
    h.get_by_label("E2 white pawn").focus();
    h.run();
    assert!(h.state().widget.navigation_active());
    h.key_press(Key::ArrowRight);
    h.run();
    assert_eq!(h.state().host_replay_right, 1);
    assert_eq!(h.state().model.focused_square(), 13);
    h.key_press(Key::Escape);
    h.run();
    assert!(!h.state().widget.blocks_host_replay_shortcuts());
    h.key_press(Key::ArrowRight);
    h.run();
    assert_eq!(h.state().host_replay_right, 2);
}

#[test]
fn host_position_update_has_current_side_to_move_in_status() {
    let mut h = harness(BoardModel::startpos());
    let _ = h.get_by_role_and_label(Role::Status, "Board ready • White to move");
    h.state_mut().model.attempt_move(12, 28, None).unwrap();
    h.run();
    let _ = h.get_by_role_and_label(Role::Status, "Board ready • Black to move");
    assert!(h.state_mut().model.undo());
    h.run();
    let _ = h.get_by_role_and_label(Role::Status, "Board ready • White to move");
}
