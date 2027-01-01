//! Shared synthetic controlled board contract.
use gigaboard_rs::{BoardAction, BoardModel, Color, ModelError, Orientation, Promotion, Role};

#[test]
fn canonical_position_and_focus_are_independent() {
    let mut model = BoardModel::startpos();
    let start = model.board96().unwrap();
    assert_eq!(
        BoardModel::from_board96(&start).unwrap().board96().unwrap(),
        start
    );
    assert_eq!(model.square_label(12), "E2 white pawn");
    assert_eq!(model.square_label(28), "E4 empty");
    let labels: Vec<_> = (0..64).map(|s| model.square_label(s)).collect();
    assert_eq!(
        labels
            .iter()
            .collect::<std::collections::HashSet<_>>()
            .len(),
        64
    );
    model.focus_square(12).unwrap();
    assert_eq!(model.focus_step(0, -1), 20);
    model.flip();
    assert_eq!(model.orientation(), Orientation::Black);
    assert_eq!(model.focus_step(0, -1), 12);
    assert_eq!(model.board96().unwrap(), start);
    assert_eq!(model.focus_square(64), Err(ModelError::InvalidSquare));
    assert!(BoardModel::from_board96(&start[..95]).is_err());
}
#[test]
fn select_legal_illegal_undo_redo_and_new_branch() {
    let mut model = BoardModel::startpos();
    let start = model.board96().unwrap();
    assert_eq!(model.select_square(12).unwrap(), BoardAction::Selected(12));
    assert_eq!(model.legal_targets(), vec![20, 28]);
    assert_eq!(
        model.attempt_move(12, 36, None).unwrap(),
        BoardAction::Rejected
    );
    assert_eq!(model.board96().unwrap(), start);
    assert_eq!(
        model.select_square(28).unwrap(),
        BoardAction::Moved {
            word: 1804,
            from: 12,
            to: 28
        }
    );
    assert_eq!(model.piece_at(28).unwrap().role, Role::Pawn);
    assert_eq!(model.side_to_move(), Color::Black);
    let after = model.board96().unwrap();
    assert_eq!(model.last_move(), Some((12, 28)));
    assert!(model.undo());
    assert_eq!(model.board96().unwrap(), start);
    assert!(model.redo());
    assert_eq!(model.board96().unwrap(), after);
    assert!(model.undo());
    assert!(matches!(
        model.attempt_move(11, 27, None).unwrap(),
        BoardAction::Moved { .. }
    ));
    assert!(!model.redo());
}
#[test]
fn promotion_requires_explicit_input_and_undo_is_exact() {
    let mut model = BoardModel::from_fen("4k3/P7/8/8/8/8/8/4K3 w - - 0 1").unwrap();
    let start = model.board96().unwrap();
    assert_eq!(
        model.attempt_move(48, 56, None).unwrap(),
        BoardAction::PromotionRequired { from: 48, to: 56 }
    );
    assert_eq!(model.board96().unwrap(), start);
    assert!(matches!(
        model.attempt_move(48, 56, Some(Promotion::Knight)).unwrap(),
        BoardAction::Moved { .. }
    ));
    assert_eq!(model.piece_at(56).unwrap().role, Role::Knight);
    assert!(model.undo());
    assert_eq!(model.board96().unwrap(), start);
}
#[test]
fn en_passant_and_castling_use_engine_facts() {
    let mut model = BoardModel::from_fen("4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1").unwrap();
    assert!(matches!(
        model.attempt_move(36, 43, None).unwrap(),
        BoardAction::Moved { .. }
    ));
    assert!(model.piece_at(35).is_none());
    assert_eq!(model.piece_at(43).unwrap().color, Color::White);
    let mut model = BoardModel::from_fen("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1").unwrap();
    assert_eq!(
        model.attempt_move(4, 6, None).unwrap(),
        BoardAction::Moved {
            word: 452,
            from: 4,
            to: 6
        }
    );
    assert_eq!(model.piece_at(6).unwrap().role, Role::King);
    assert_eq!(model.piece_at(5).unwrap().role, Role::Rook);
}
#[test]
fn checked_move_that_ignores_check_is_rejected() {
    let mut model = BoardModel::from_fen("4r1k1/8/8/8/8/8/P7/4K3 w - - 0 1").unwrap();
    let start = model.board96().unwrap();
    assert_eq!(
        model.attempt_move(8, 16, None).unwrap(),
        BoardAction::Rejected
    );
    assert_eq!(model.board96().unwrap(), start);
}
