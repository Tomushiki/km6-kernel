Scalar NeZha 5.10.275 + zswap (z3fold default, zbud built in) for KM6

1. Upload this zip to the km6-kernel repo (drag into the file list).
2. In the terminal, at the repo root:
     unzip -o km6-scalar-zswap.zip && rm km6-scalar-zswap.zip
     git add .github scalar && git commit -m "Scalar NeZha 5.10.275 + zswap" && git push
3. GitHub > Actions > scalar-zswap > Run workflow.
4. When all three jobs are green, download the "zswap" artifact.
   The flashable zip is inside it. Do not flash if abi-check is red.

Before flashing: keep a copy of your current boot image (the active slot).
