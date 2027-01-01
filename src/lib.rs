//! Framework-neutral board model for experimental native adapter comparisons.
//!
//! Uses GigaChess for all chess legality; no toolkit or production API selected.
#![forbid(unsafe_code)]

use gigachess::{
    Board, Move, Square,
    move_event::{MoveAction, MoveEvent},
};
pub use gigachess::{Color, Role};
/// View of a piece on an occupied square.
pub type PieceView = gigachess::Piece;

/// Visible board orientation.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Orientation {
    /// White at bottom.
    White,
    /// Black at bottom.
    Black,
}

/// Explicit promotion choice.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Promotion {
    /// Promote to knight.
    Knight,
    /// Promote to bishop.
    Bishop,
    /// Promote to rook.
    Rook,
    /// Promote to queen.
    Queen,
}
impl Promotion {
    fn role(self) -> Role {
        match self {
            Self::Knight => Role::Knight,
            Self::Bishop => Role::Bishop,
            Self::Rook => Role::Rook,
            Self::Queen => Role::Queen,
        }
    }
}
/// Result of an explicit host action.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum BoardAction {
    /// Square selected.
    Selected(u8),
    /// Selection dismissed.
    Deselected,
    /// Accepted legal move, original canonical moves2 word and visible from/to.
    Moved {
        /// Canonical word.
        word: u16,
        /// Origin square.
        from: u8,
        /// Actual destination square.
        to: u8,
    },
    /// No state mutation occurred; choose one of four promotion roles.
    PromotionRequired {
        /// Origin.
        from: u8,
        /// Destination.
        to: u8,
    },
    /// Illegal action; board state remains intact.
    Rejected,
    /// No change.
    Unchanged,
}
/// Invalid input or bounded history error.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ModelError {
    /// Outside 0..63.
    InvalidSquare,
    /// Invalid position representation.
    InvalidPosition,
    /// Experimental history capacity exhausted.
    HistoryLimit,
}
impl std::fmt::Display for ModelError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "{self:?}")
    }
}
impl std::error::Error for ModelError {}

const HISTORY_LIMIT: usize = 4096;
#[derive(Clone, Copy)]
struct Snapshot {
    board: Board,
    last: Option<(u8, u8)>,
}

/// Controlled local demo state. Renderers own no chess legality.
pub struct BoardModel {
    board: Board,
    orientation: Orientation,
    focus: u8,
    selected: Option<u8>,
    last: Option<(u8, u8)>,
    past: Vec<Snapshot>,
    future: Vec<Snapshot>,
}
impl BoardModel {
    fn new(board: Board) -> Self {
        Self {
            board,
            orientation: Orientation::White,
            focus: 4,
            selected: None,
            last: None,
            past: Vec::new(),
            future: Vec::new(),
        }
    }
    /// Standard start position.
    pub fn startpos() -> Self {
        Self::new(Board::startpos())
    }
    /// Parse a source FEN once at the admission boundary.
    pub fn from_fen(fen: &str) -> Result<Self, ModelError> {
        gigachess::fen::parse_fen(fen)
            .map(Self::new)
            .map_err(|_| ModelError::InvalidPosition)
    }
    /// Admit canonical Board96.
    pub fn from_board96(bytes: &[u8]) -> Result<Self, ModelError> {
        Board::from_board96(bytes)
            .map(Self::new)
            .map_err(|_| ModelError::InvalidPosition)
    }
    /// Exact canonical Board96 result.
    pub fn board96(&self) -> Result<[u8; 96], ModelError> {
        self.board
            .to_board96()
            .map_err(|_| ModelError::InvalidPosition)
    }
    /// Formatting at the output boundary.
    pub fn fen(&self) -> String {
        self.board.to_fen()
    }
    /// Occupant of the raw square (a1=0); invalid also returns None.
    pub fn piece_at(&self, square: u8) -> Option<PieceView> {
        Square::try_new(square).and_then(|s| self.board.piece_at(s))
    }
    /// Side to move.
    pub fn side_to_move(&self) -> Color {
        self.board.turn()
    }
    /// Current visible orientation.
    pub fn orientation(&self) -> Orientation {
        self.orientation
    }
    /// Flip only presentation, retaining focus and position.
    pub fn flip(&mut self) {
        self.orientation = match self.orientation {
            Orientation::White => Orientation::Black,
            Orientation::Black => Orientation::White,
        };
    }
    /// Raw focused square.
    pub fn focused_square(&self) -> u8 {
        self.focus
    }
    /// Set raw focused square.
    pub fn focus_square(&mut self, square: u8) -> Result<(), ModelError> {
        Square::try_new(square).ok_or(ModelError::InvalidSquare)?;
        self.focus = square;
        Ok(())
    }
    /// Move keyboard focus by screen columns/rows (right/down), clamped at edges.
    pub fn focus_step(&mut self, dx: i8, dy: i8) -> u8 {
        let sign = if self.orientation == Orientation::White {
            1i16
        } else {
            -1
        };
        let file = (i16::from(self.focus % 8) + sign * i16::from(dx)).clamp(0, 7);
        let rank = (i16::from(self.focus / 8) - sign * i16::from(dy)).clamp(0, 7);
        self.focus = (rank * 8 + file) as u8;
        self.focus
    }
    /// Currently selected origin.
    pub fn selected_square(&self) -> Option<u8> {
        self.selected
    }
    /// Last accepted move's visible origin/destination.
    pub fn last_move(&self) -> Option<(u8, u8)> {
        self.last
    }
    /// Clear selection without changing the game.
    pub fn cancel_selection(&mut self) {
        self.selected = None;
    }
    fn event(move_: Move, board: &Board) -> Option<(u8, u8, bool)> {
        let e = MoveEvent::from_validated(board, move_)?;
        match e.action {
            MoveAction::Piece {
                from,
                to,
                castle_rook,
                ..
            } => Some((from.index() as u8, to.index() as u8, castle_rook.is_some())),
            MoveAction::Null => None,
        }
    }
    /// Exact legal target squares for the selected origin. Castling may use
    /// its canonical rook origin or visible king destination where unambiguous.
    pub fn legal_targets(&self) -> Vec<u8> {
        let Some(from) = self.selected else {
            return Vec::new();
        };
        let mut out = Vec::new();
        for m in self
            .board
            .legal_moves()
            .into_iter()
            .filter(|m| m.from().index() == usize::from(from))
        {
            out.push(m.to().index() as u8);
            if let Some((_, to, true)) = Self::event(m, &self.board)
                && to != from
            {
                out.push(to)
            }
        }
        out.sort_unstable();
        out.dedup();
        out
    }
    /// Explicitly activate a square: select, deselect or attempt an existing move.
    pub fn select_square(&mut self, square: u8) -> Result<BoardAction, ModelError> {
        self.focus_square(square)?;
        if self.selected == Some(square) {
            self.selected = None;
            return Ok(BoardAction::Deselected);
        }
        if let Some(from) = self.selected {
            let action = self.attempt_move(from, square, None)?;
            if action != BoardAction::Rejected {
                return Ok(action);
            }
        }
        if self
            .piece_at(square)
            .is_some_and(|p| p.color == self.board.turn())
        {
            self.selected = Some(square);
            Ok(BoardAction::Selected(square))
        } else {
            Ok(BoardAction::Rejected)
        }
    }
    /// Attempt a typed move. Exact canonical candidate wins over an ambiguous
    /// Chess960 displayed destination. No promotion is silently selected.
    pub fn attempt_move(
        &mut self,
        from: u8,
        to: u8,
        promotion: Option<Promotion>,
    ) -> Result<BoardAction, ModelError> {
        let from_sq = Square::try_new(from).ok_or(ModelError::InvalidSquare)?;
        let to_sq = Square::try_new(to).ok_or(ModelError::InvalidSquare)?;
        let moves = self.board.legal_moves();
        let exact = moves.iter().any(|m| m.from() == from_sq && m.to() == to_sq);
        let mut candidates = moves.iter().copied().filter(|m| {
            m.from() == from_sq
                && if exact {
                    m.to() == to_sq
                } else {
                    Self::event(*m, &self.board).is_some_and(|(_, dst, castle)| castle && dst == to)
                }
        });
        if promotion.is_none() && candidates.clone().any(|m| m.promotion().is_some()) {
            return Ok(BoardAction::PromotionRequired { from, to });
        }
        let Some(m) = candidates.find(|m| m.promotion() == promotion.map(Promotion::role)) else {
            return Ok(BoardAction::Rejected);
        };
        if self.past.len() >= HISTORY_LIMIT {
            return Err(ModelError::HistoryLimit);
        }
        let Some((visible_from, visible_to, _)) = Self::event(m, &self.board) else {
            return Ok(BoardAction::Rejected);
        };
        let old = Snapshot {
            board: self.board,
            last: self.last,
        };
        if self.board.play(m).is_err() {
            return Ok(BoardAction::Rejected);
        }
        self.past.push(old);
        self.future.clear();
        self.last = Some((visible_from, visible_to));
        self.selected = None;
        self.focus = visible_to;
        Ok(BoardAction::Moved {
            word: m.word(),
            from: visible_from,
            to: visible_to,
        })
    }
    /// Restore prior position; presentation orientation unchanged.
    pub fn undo(&mut self) -> bool {
        let Some(old) = self.past.pop() else {
            return false;
        };
        self.future.push(Snapshot {
            board: self.board,
            last: self.last,
        });
        self.board = old.board;
        self.last = old.last;
        self.selected = None;
        true
    }
    /// Restore next retained history position.
    pub fn redo(&mut self) -> bool {
        let Some(next) = self.future.pop() else {
            return false;
        };
        self.past.push(Snapshot {
            board: self.board,
            last: self.last,
        });
        self.board = next.board;
        self.last = next.last;
        self.selected = None;
        true
    }
    /// Stable English square label for the initial shared accessibility fixture.
    pub fn square_label(&self, square: u8) -> String {
        let Some(s) = Square::try_new(square) else {
            return String::from("Invalid square");
        };
        let name = s.to_string().to_ascii_uppercase();
        match self.piece_at(square) {
            Some(p) => format!(
                "{name} {} {}",
                match p.color {
                    Color::White => "white",
                    Color::Black => "black",
                },
                match p.role {
                    Role::Pawn => "pawn",
                    Role::Knight => "knight",
                    Role::Bishop => "bishop",
                    Role::Rook => "rook",
                    Role::Queen => "queen",
                    Role::King => "king",
                }
            ),
            None => format!("{name} empty"),
        }
    }
}
