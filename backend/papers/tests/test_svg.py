from django.test import SimpleTestCase

from papers.svg import InvalidSvg, clean_svg

SHAPES = "".join(f'<rect x="{i}" y="0" width="5" height="5" fill="#fff6e0"/>' for i in range(10))


def wrap(inner: str, attrs: str = 'viewBox="0 0 400 400"') -> str:
    return f'<svg xmlns="http://www.w3.org/2000/svg" {attrs}>{SHAPES}{inner}</svg>'


class CleanSvgTests(SimpleTestCase):
    def test_keeps_drawing_and_animation_hooks(self):
        out = clean_svg(wrap('<g data-anim="drift" data-dx="6"><circle cx="1" cy="2" r="3" '
                             'fill="url(#why-sky)" stroke="#5a4334" stroke-width="3"/></g>'))
        self.assertIn('data-anim="drift"', out)
        self.assertIn('data-dx="6"', out)
        self.assertIn('fill="url(#why-sky)"', out)
        self.assertTrue(out.startswith('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 400">'))

    def test_removes_anything_active_or_textual(self):
        out = clean_svg(wrap(
            '<script>alert(1)</script><text x="1" y="1">Hello</text><image href="http://x/y.png"/>'
            '<foreignObject><div/></foreignObject><style>*{}</style>'
            '<a href="javascript:alert(1)"><rect width="1" height="1"/></a>'
            '<rect width="1" height="1" onload="alert(1)" style="fill:red" class="x" '
            'fill="url(http://evil/x)" transform="rotate(5 1 1)"/>',
            attrs='viewBox="0 0 10 10" width="99" onload="alert(1)"',
        ))
        for bad in ("script", "alert", "Hello", "image", "foreignObject", "style", "javascript",
                    "class=", "evil", 'width="99"', "<a"):
            self.assertNotIn(bad, out)
        self.assertIn('transform="rotate(5 1 1)"', out)
        self.assertIn('viewBox="0 0 400 400"', out)

    def test_drops_unknown_motion(self):
        self.assertNotIn("data-anim", clean_svg(wrap('<g data-anim="explode"><rect width="1" height="1"/></g>')))

    def test_rejects_broken_empty_or_foreign_markup(self):
        for markup in ("<svg><rect>", "", '<svg xmlns="http://www.w3.org/2000/svg"><rect/></svg>',
                       "<html><body/></html>",
                       '<!DOCTYPE svg [<!ENTITY x "y">]><svg xmlns="http://www.w3.org/2000/svg"/>'):
            with self.assertRaises(InvalidSvg, msg=markup):
                clean_svg(markup)
