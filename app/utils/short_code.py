"""Short-code generation.

Original MERN equivalent:
    - utils/helper.js: `generateNanoId(length)` -> `nanoid(length)`

Thin wrapper kept in its own module (rather than inline in
`short_url_service.py`) so it's independently unit-testable and so the
alphabet constant has one home instead of being duplicated wherever a
code needs generating.
"""

from nanoid import generate as _nanoid_generate

# Matches the `nanoid` npm package's default alphabet exactly, so
# generated codes are visually indistinguishable in style from the
# original app's output.
NANOID_ALPHABET = "useandom-26T198340PX75pxJACKVERYMINDBUSHWOLF_GQZbfghjklqvwyzrict"


def generate_short_code(length: int) -> str:
    """Original: `generateNanoId(length)`."""
    return _nanoid_generate(NANOID_ALPHABET, length)
