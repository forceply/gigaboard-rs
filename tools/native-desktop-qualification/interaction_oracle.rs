//! Test-only independent explicit FEN corpus using the pinned shared codec.
//! This does not replay moves or depend on either native adapter.
fn main() {
    use gigachess::fen::parse_fen;
    let fixtures = [
        ("start", "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"),
        ("e4", "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1"),
        ("d5", "rnbqkbnr/ppp1pppp/8/3p4/4P3/8/PPPP1PPP/RNBQKBNR w KQkq d6 0 2"),
        ("promotion_start", "7k/P7/8/8/8/8/8/7K w - - 0 1"),
        ("queen", "Q6k/8/8/8/8/8/8/7K b - - 0 1"),
    ];
    for (name, fen) in fixtures {
        let board = parse_fen(fen).expect("authored fixture");
        let bytes = board.to_board96().expect("checked Board96");
        let encoded: String = bytes.iter().map(|b| format!("{b:02x}")).collect();
        println!("{name} {encoded}");
    }
}
