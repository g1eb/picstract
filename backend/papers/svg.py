"""Cleaning model-written SVG before it is stored and inlined into our pages.

Only a small allow-list of drawing elements and presentation attributes survives. Anything
else (scripts, event handlers, links, text, external references, CSS) is dropped, so an SVG
we serve can never run code, load anything or say anything.
"""

import re
import xml.etree.ElementTree as ET

from defusedxml import ElementTree as SafeET
from defusedxml.common import DefusedXmlException

from .drawing import MOTIONS

SVG_NS = "http://www.w3.org/2000/svg"
VIEWBOX = "0 0 400 400"
MAX_CHARS = 60_000

DRAWABLE = {"path", "rect", "circle", "ellipse", "line", "polyline", "polygon"}
ELEMENTS = DRAWABLE | {"svg", "g", "defs", "clipPath", "linearGradient", "radialGradient", "stop"}

ATTRIBUTES = {
    # geometry
    "x", "y", "width", "height", "rx", "ry", "cx", "cy", "r", "x1", "y1", "x2", "y2",
    "d", "points", "fx", "fy", "offset", "viewBox",
    # paint
    "fill", "fill-opacity", "fill-rule", "stroke", "stroke-width", "stroke-opacity",
    "stroke-linejoin", "stroke-linecap", "stroke-dasharray", "stroke-dashoffset",
    "stroke-miterlimit", "opacity", "stop-color", "stop-opacity", "clip-path", "clip-rule",
    "gradientUnits", "gradientTransform", "clipPathUnits", "spreadMethod", "paint-order",
    # structure and our animation hooks
    "transform", "id", "data-anim", "data-dx",
}

# A paint or clip reference may only point inside the same drawing.
LOCAL_URL = re.compile(r"^url\(#[A-Za-z][\w-]*\)$")
ID = re.compile(r"^[A-Za-z][\w-]{0,63}$")
SAFE_VALUE = re.compile(r"^[\w\s.,#%()+-]*$")


class InvalidSvg(Exception):
    pass


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _clean_attributes(element: ET.Element) -> None:
    for name in list(element.attrib):
        value = element.attrib[name].strip()
        keep = (
            name in ATTRIBUTES
            and len(value) <= 20_000
            and SAFE_VALUE.match(value)
            and ("url(" not in value or LOCAL_URL.match(value))
        )
        if name == "id":
            keep = keep and ID.match(value)
        elif name == "data-anim":
            keep = value in MOTIONS
        elif name == "data-dx":
            keep = keep and re.fullmatch(r"-?\d{1,3}(\.\d+)?", value)
        if not keep:
            del element.attrib[name]


def _clean_children(element: ET.Element) -> None:
    for child in list(element):
        if not isinstance(child.tag, str) or _local(child.tag) not in ELEMENTS:
            element.remove(child)
            continue
        child.tag = f"{{{SVG_NS}}}{_local(child.tag)}"
        child.text = child.tail = None
        _clean_attributes(child)
        _clean_children(child)


def clean_svg(markup: str) -> str:
    """Return a safe, self-contained copy of `markup`, or raise InvalidSvg."""
    markup = markup.strip()
    if not markup or len(markup) > MAX_CHARS:
        raise InvalidSvg(f"unexpected size ({len(markup)} characters)")
    try:
        root = SafeET.fromstring(markup, forbid_dtd=True)
    except (ET.ParseError, DefusedXmlException) as exc:
        raise InvalidSvg(f"not well-formed: {exc}") from exc
    if _local(root.tag) != "svg":
        raise InvalidSvg("the root element is not <svg>")

    root.tag = f"{{{SVG_NS}}}svg"
    root.attrib = {"viewBox": VIEWBOX}
    root.text = root.tail = None
    _clean_children(root)

    shapes = sum(1 for el in root.iter() if _local(el.tag) in DRAWABLE)
    if shapes < 10:
        raise InvalidSvg(f"too little drawn ({shapes} shapes)")

    ET.register_namespace("", SVG_NS)
    return ET.tostring(root, encoding="unicode", short_empty_elements=True)
