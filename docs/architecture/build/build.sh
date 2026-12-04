#!/bin/bash
set -e
cd "$(dirname "$0")/.."  # = docs/architecture
python3 registers/build_registers.py
pandoc -o build/ref.docx --print-default-data-file reference.docx
python3 build/make_ref.py
(cd src && pandoc 00_front.md [A-T]_*.md Y_appendix_A.md Y_appendix_B.md Z_appendices.md -f markdown+tex_math_dollars -t docx --reference-doc=../build/ref.docx --toc --toc-depth=2 --resource-path=.:../img -o ../build/raw.docx)
python3 build/post.py build/raw.docx build/post.docx
(cd build && timeout 900 python3 uno_update.py post.docx lo.docx PEEP.pdf)
