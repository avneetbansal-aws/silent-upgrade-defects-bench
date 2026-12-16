#!/bin/zsh
# usage: cluster.sh up|down <target_minor>
export PATH=/opt/homebrew/bin:/usr/local/bin:$PATH
t=$2
case $t in 22) img=v1.22.17;; 25) img=v1.25.16;; 26) img=v1.26.15;; 29) img=v1.29.14;; 32) img=v1.32.5;; *) echo bad; exit 1;; esac
if [ "$1" = up ]; then kind create cluster --name k1$t --image kindest/node:$img --wait 180s; else kind delete cluster --name k1$t; fi
