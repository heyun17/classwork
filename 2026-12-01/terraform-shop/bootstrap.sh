#!/bin/bash
set -eux
dnf install -y nginx
echo '<h1>Shop Terraform Lab</h1>' > /usr/share/nginx/html/index.html
systemctl enable --now nginx