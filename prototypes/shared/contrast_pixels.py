"""Pixel admission for the fixed real native test position (e2-e4, flipped).
The caller supplies independently measured semantic-cell window bounds.
No model/screenshot fabrication and no native screen-reader speech claim.
"""
def monochrome_pixels(rgb, cells, bounds_key):
    findings={}
    for sq,body,tile in (("A1",255,0),("H1",255,255),("A8",0,255),("H8",0,0)):
        x,y,w,h=cells[sq][bounds_key]
        assert min(w,h)>=16, (sq,w,h)
        # Rook center intersects the body, not outline/detail. The exact
        # fixture keeps all four original rooks on the four combinations.
        center=rgb.crop((x+int(w*.43),y+int(h*.43),x+int(w*.57),y+int(h*.57)))
        body_pixels=list(center.getdata())
        solid=sum(all(abs(v-body)<=12 for v in pixel) for pixel in body_pixels)
        assert solid>=len(body_pixels)*.75, ("non-solid rook body",sq,solid,len(body_pixels),body)
        crop=rgb.crop((x+int(w*.10),y+int(h*.10),x+int(w*.90),y+int(h*.90)))
        pixels=list(crop.getdata())
        visible=sum(all(abs(v-tile)>=128 for v in pixel) for pixel in pixels)
        assert visible>=len(pixels)*.025, ("invisible rook",sq,visible,len(pixels))
        findings[sq]={"solid_body_fraction":solid/len(body_pixels),
                      "contrasting_piece_fraction":visible/len(pixels)}
    for sq in ("E2","E4"):
        x,y,w,h=cells[sq][bounds_key]
        cell=rgb.crop((x,y,x+w,y+h))
        pixels=list(cell.getdata())
        yellow=sum(r>=240 and 170<=g<=230 and b<=35 for r,g,b in pixels)
        assert 5<=yellow<len(pixels)*.12, ("last-move marker missing or fills tile",sq,yellow,len(pixels))
        findings[sq]={"gold_marker_pixels":yellow,"area_fraction":yellow/len(pixels)}
    # E2 is an empty light cell in the checked replay. Its center must
    # remain pure white rather than the former full yellow highlight.
    x,y,w,h=cells["E2"][bounds_key]
    assert all(v>=243 for v in rgb.getpixel((x+w//2,y+h//2))), "last move replaced white tile"
    return findings
