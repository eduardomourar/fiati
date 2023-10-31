#!/bin/sh

chown -R root:root /smith/ /github/home/
mkdir /smith/results /smith/source /smith/tests
cp preflight run.sh wscript /smith/
cp --recursive results/* /smith/results/
cp --recursive source/* /smith/source/
cp --recursive tests/* /smith/tests/
cd /smith

smith version
./preflight
smith configure build -v
if [ "$1" = "--test" ]; then
    smith test ttfcheck validate -vv
    fontlint ./results/fiati-regular.otf ./results/fiati-regular.ttf 2>&1 | tee -a ./results/fiati-regular_fontlint.log
fi
if [ "$1" = "--release" ]; then
    smith zip --release -vv
fi
