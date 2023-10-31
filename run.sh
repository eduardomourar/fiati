#!/bin/sh

smith version
./preflight
smith configure build -v
if [ "$1" = "--test" ]; then
    smith test ttfcheck validate -vv
    fontlint ./results/fiati-regular.otf 2>&1 | tee -a ./results/fiati-regular_otf_fontlint.log
    fontlint ./results/fiati-regular.ttf 2>&1 | tee -a ./results/fiati-regular_ttf_fontlint.log
fi
if [ "$1" = "--release" ]; then
    smith zip --release -vv
fi
