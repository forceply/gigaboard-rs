//! Prototype-only palette for our own bundled Giga Diagram SVG geometry.
//! The original MIT artwork remains untouched. No chess model or input logic.
pub const LAST_COLOR: [u8; 3] = [255, 204, 0];
pub const SELECTION_COLOR: [u8; 3] = [0, 212, 255];

/// Top-right and bottom-left markers leave rank/file coordinates and the
/// piece center alone. A dark backing keeps gold visible on white squares.
pub fn corner_extent(side: f32) -> (f32, f32, f32) {
    let length = (side * 0.22).clamp(8., 18.);
    let thickness = (side * 0.07).clamp(4., 6.);
    let inset = (side * 0.065).clamp(2., 5.);
    (length, thickness, inset)
}

/// Flat, opaque white or black bodies with opposite-color identifying detail.
/// Retain the original defining edge geometry. White pieces on a black
/// square use a white edge to unite their silhouette, not a black stroke
/// that disappears into the tile. Black pieces on black use a white halo.
/// On white squares all defining edges remain black.
/// Only our twelve known embedded originals are admitted by callers.
pub fn monochrome_svg(original: &[u8], black: bool, on_dark: bool) -> Vec<u8> {
    derive_svg(original, black, on_dark, false)
}

/// A floating piece may cross either tile, so retain the black defining
/// edge plus a white exterior halo for both colors.
pub fn floating_svg(original: &[u8], black: bool) -> Vec<u8> {
    derive_svg(original, black, false, true)
}

fn derive_svg(original: &[u8], black: bool, on_dark: bool, floating: bool) -> Vec<u8> {
    let text = std::str::from_utf8(original).expect("bundled SVG UTF-8");
    let style_start = text.find("<style>").expect("bundled SVG style") + "<style>".len();
    let style_end = text.find("</style>").expect("bundled SVG style end");
    assert!(style_start < style_end);
    let body = if black { "#000000" } else { "#ffffff" };
    let detail = if black { "#ffffff" } else { "#000000" };
    let edge = if !black && on_dark {
        "#ffffff"
    } else {
        "#000000"
    };
    let style = format!(
        "\n.main,.shade,.highlight,.medium,.facet{{fill:{body};stroke:none}}\n.edge{{fill:none;stroke:{edge};stroke-width:5.2;stroke-linejoin:round;stroke-linecap:round}}\n.detail-fill{{fill:{detail}}}\n.detail-line{{fill:none;stroke:{detail};stroke-width:2.1;stroke-linecap:round}}\n.slash{{fill:none;stroke:{detail};stroke-width:5.2;stroke-linecap:round}}\n.halo{{fill:none;stroke:#ffffff;stroke-width:9.2;stroke-linejoin:round;stroke-linecap:round}}\n"
    );
    let rest = &text[style_end..];
    let mut out = String::with_capacity(text.len() + 1024);
    out.push_str(&text[..style_start]);
    out.push_str(&style);
    for segment in rest.split_inclusive("/>") {
        if (black && on_dark || floating) && segment.ends_with("class=\"edge\"/>") {
            let start = segment.rfind('<').expect("bundled edge element");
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

#[cfg(test)]
mod tests {
    use super::*;

    const ASSETS: [(&[u8], bool); 12] = [
        (include_bytes!("../../assets/pieces/wP.svg"), false),
        (include_bytes!("../../assets/pieces/wN.svg"), false),
        (include_bytes!("../../assets/pieces/wB.svg"), false),
        (include_bytes!("../../assets/pieces/wR.svg"), false),
        (include_bytes!("../../assets/pieces/wQ.svg"), false),
        (include_bytes!("../../assets/pieces/wK.svg"), false),
        (include_bytes!("../../assets/pieces/bP.svg"), true),
        (include_bytes!("../../assets/pieces/bN.svg"), true),
        (include_bytes!("../../assets/pieces/bB.svg"), true),
        (include_bytes!("../../assets/pieces/bR.svg"), true),
        (include_bytes!("../../assets/pieces/bQ.svg"), true),
        (include_bytes!("../../assets/pieces/bK.svg"), true),
    ];

    #[test]
    fn all_original_geometries_and_defining_edges_survive_exactly() {
        for (svg, black) in ASSETS {
            let text = std::str::from_utf8(svg).unwrap();
            let lf = text.replace("\r\n", "\n");
            let crlf = lf.replace('\n', "\r\n");
            for original in [text, lf.as_str(), crlf.as_str()] {
                for (on_dark, floating) in [(false, false), (true, false), (false, true)] {
                    let result = if floating {
                        floating_svg(original.as_bytes(), black)
                    } else {
                        monochrome_svg(original.as_bytes(), black, on_dark)
                    };
                    let result = std::str::from_utf8(&result).unwrap();
                    let old_start = original.find("<style>").unwrap() + "<style>".len();
                    let old_end = original.find("</style>").unwrap();
                    let new_start = result.find("<style>").unwrap() + "<style>".len();
                    let new_end = result.find("</style>").unwrap();
                    assert_eq!(&result[..new_start], &original[..old_start]);
                    let edges = original.matches("class=\"edge\"/>").count();
                    assert!(edges > 0);
                    assert_eq!(result.matches("class=\"edge\"/>").count(), edges);
                    assert_eq!(
                        result.matches("class=\"halo\"/>").count(),
                        if black && on_dark || floating {
                            edges
                        } else {
                            0
                        }
                    );
                    let mut recovered = String::new();
                    for segment in result[new_end..].split_inclusive("/>") {
                        if segment.ends_with("class=\"halo\"/>") {
                            recovered.push_str(&segment[..segment.rfind('<').unwrap()]);
                        } else {
                            recovered.push_str(segment);
                        }
                    }
                    assert_eq!(recovered, &original[old_end..]);
                    let css = &result[new_start..new_end];
                    let body = if black { "#000000" } else { "#ffffff" };
                    let detail = if black { "#ffffff" } else { "#000000" };
                    assert!(css.contains(&format!(
                        ".main,.shade,.highlight,.medium,.facet{{fill:{body};stroke:none}}"
                    )));
                    let edge = if !black && on_dark {
                        "#ffffff"
                    } else {
                        "#000000"
                    };
                    assert!(css.contains(&format!(".edge{{fill:none;stroke:{edge};")));
                    assert!(css.contains(&format!(".detail-fill{{fill:{detail}}}")));
                    assert!(css.contains(&format!(".slash{{fill:none;stroke:{detail};")));
                }
            }
        }
    }

    #[test]
    fn markers_leave_center_and_coordinates_free() {
        assert_ne!(LAST_COLOR, SELECTION_COLOR);
        for size in [25., 38., 80., 160., 256.] {
            let (length, thickness, inset) = corner_extent(size);
            assert!(length + inset < size / 2.);
            assert!(thickness >= 4. && thickness < length);
            assert!(inset >= 2.);
        }
    }
}
