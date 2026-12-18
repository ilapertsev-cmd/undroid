# Third-party notices

The QEMU disk uses [r-efi 7.2.0](https://crates.io/crates/r-efi/7.2.0)
(r-efi contributors), [adler2 2.0.1](https://crates.io/crates/adler2/2.0.1)
(Jonas Schievink and contributors) and
[miniz_oxide 0.8.9](https://crates.io/crates/miniz_oxide/0.8.9), under
their MIT options. See Cargo.lock for exact versions and checksums.
QEMU, EDK II, build tools and font files are installed separately.
Optional hardware targets fetch U-Boot and board-specific files separately;
their sources and checksums are listed in the respective build scripts.

## MIT License

- Copyright 2013-2014 RAD Game Tools and Valve Software
- Copyright 2010-2014 Rich Geldreich and Tenacious Software LLC
- Copyright (c) 2017 Frommi
- Copyright (c) 2017-2024 oyvindln
- Copyright (C) Jonas Schievink
- Copyright (c) r-efi contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
