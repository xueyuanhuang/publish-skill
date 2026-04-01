#!/usr/bin/env python3
"""
微信公众号发布脚本
Markdown → HTML → 上传封面 → 创建草稿

用法:
    echo "markdown内容" | python3 wechat_publish.py --title "标题" --cover cover.jpg
    python3 wechat_publish.py --title "标题" --cover cover.jpg --markdown-file article.md
    echo "markdown内容" | python3 wechat_publish.py --title "标题" --cover cover.jpg --cta "CTA文本"

参数:
    --title       文章标题（必填）
    --cover       封面图路径（必填）
    --author      作者名（可选，默认从 .env 读取）
    --digest      摘要（可选，默认取正文前54字）
    --cta         CTA 文本（可选）
    --markdown-file  从文件读取 markdown（可选，默认从 stdin 读取）
    --dry-run     只生成 HTML，不推送微信
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path

import mistune
import requests
from premailer import transform

SCRIPT_DIR = Path(__file__).parent
SKILLS_DIR = SCRIPT_DIR.parent
ENV_FILE = SKILLS_DIR / ".env"
TEMPLATE_FILE = SKILLS_DIR / "templates" / "wechat.html"
CSS_FILE = SKILLS_DIR / "templates" / "wechat.css"


def load_env():
    """从 .env 文件加载配置"""
    env = {}
    if not ENV_FILE.exists():
        print(f"错误: 找不到 .env 文件: {ENV_FILE}", file=sys.stderr)
        sys.exit(1)
    with open(ENV_FILE) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" in line:
                key, value = line.split("=", 1)
                env[key.strip()] = value.strip()
    return env


def md_to_wechat_html(md_text, cta_text=None):
    """Markdown → 微信兼容 HTML（inline CSS）"""

    # 1. 用 mistune 解析 markdown 为标准 HTML（启用表格插件）
    md = mistune.create_markdown(plugins=['table'])
    content_html = md(md_text)

    # 2. 读取模板和 CSS
    template = TEMPLATE_FILE.read_text() if TEMPLATE_FILE.exists() else '<div class="wechat-article">{{CONTENT}}{{CTA}}</div>'
    css = CSS_FILE.read_text() if CSS_FILE.exists() else ""

    # 3. CTA
    cta_html = ""
    if cta_text:
        cta_html = f'<p class="wechat-cta">{cta_text}</p>'

    # 4. 组装完整 HTML（带 <style> 块）
    html_body = template.replace("{{CONTENT}}", content_html).replace("{{CTA}}", cta_html)

    full_html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8">
<style>{css}</style>
</head><body>{html_body}</body></html>"""

    # 5. 用 premailer 将 CSS 转为 inline style
    inlined = transform(
        full_html,
        strip_important=False,
        keep_style_tags=False,
        cssutils_logging_level="CRITICAL",
    )

    # 6. 提取 body 内容（微信只要 body 里的 HTML）
    body_match = re.search(r"<body[^>]*>(.*)</body>", inlined, re.DOTALL)
    result = body_match.group(1).strip() if body_match else inlined

    # 7. 清理列表标签间的空白（微信会把换行渲染成空列表项）
    result = re.sub(r"<ol([^>]*)>\s*", r"<ol\1>", result)
    result = re.sub(r"\s*</ol>", "</ol>", result)
    result = re.sub(r"<ul([^>]*)>\s*", r"<ul\1>", result)
    result = re.sub(r"\s*</ul>", "</ul>", result)
    result = re.sub(r"</li>\s*<li", "</li><li", result)

    return result


def get_access_token(app_id, app_secret):
    """获取微信 access_token"""
    url = "https://api.weixin.qq.com/cgi-bin/token"
    params = {
        "grant_type": "client_credential",
        "appid": app_id,
        "secret": app_secret,
    }
    resp = requests.get(url, params=params, timeout=10)
    data = resp.json()
    if "access_token" not in data:
        print(f"获取 access_token 失败: {data}", file=sys.stderr)
        sys.exit(1)
    return data["access_token"]


def upload_cover(access_token, image_path):
    """上传封面图为永久素材，返回 media_id"""
    url = f"https://api.weixin.qq.com/cgi-bin/material/add_material?access_token={access_token}&type=thumb"
    with open(image_path, "rb") as f:
        files = {"media": (os.path.basename(image_path), f, "image/jpeg")}
        resp = requests.post(url, files=files, timeout=30)
    data = resp.json()
    if "media_id" not in data:
        print(f"上传封面失败: {data}", file=sys.stderr)
        sys.exit(1)
    print(f"封面上传成功: media_id={data['media_id']}", file=sys.stderr)
    return data["media_id"]


def create_draft(access_token, title, content_html, thumb_media_id, author="", digest=""):
    """创建草稿"""
    url = f"https://api.weixin.qq.com/cgi-bin/draft/add?access_token={access_token}"
    article = {
        "title": title,
        "author": author,
        "digest": digest,
        "content": content_html,
        "thumb_media_id": thumb_media_id,
        "need_open_comment": 1,
        "only_fans_can_comment": 0,
    }
    payload = {"articles": [article]}
    data_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    resp = requests.post(url, data=data_bytes, headers={"Content-Type": "application/json; charset=utf-8"}, timeout=30)
    data = resp.json()
    if "media_id" not in data:
        print(f"创建草稿失败: {data}", file=sys.stderr)
        sys.exit(1)
    return data["media_id"]


def main():
    parser = argparse.ArgumentParser(description="微信公众号发布脚本")
    parser.add_argument("--title", required=True, help="文章标题")
    parser.add_argument("--cover", required=True, help="封面图路径")
    parser.add_argument("--author", help="作者名（默认从 .env 读取）")
    parser.add_argument("--digest", help="摘要（默认取正文前54字）")
    parser.add_argument("--cta", help="CTA 文本")
    parser.add_argument("--markdown-file", help="从文件读取 markdown")
    parser.add_argument(
        "--dry-run", action="store_true", help="只生成 HTML，不推送"
    )
    args = parser.parse_args()

    env = load_env()

    # 读取 markdown
    if args.markdown_file:
        md_text = Path(args.markdown_file).read_text()
    else:
        md_text = sys.stdin.read()

    if not md_text.strip():
        print("错误: 没有输入 markdown 内容", file=sys.stderr)
        sys.exit(1)

    # 转 HTML
    full_html = md_to_wechat_html(md_text, args.cta)

    if args.dry_run:
        # dry-run 输出完整的可预览 HTML
        css = CSS_FILE.read_text() if CSS_FILE.exists() else ""
        print(f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{css}</style></head><body>{full_html}</body></html>")
        return

    # 微信 API
    app_id = env.get("WECHAT_APP_ID", "")
    app_secret = env.get("WECHAT_APP_SECRET", "")
    if not app_id or app_id == "xxx" or not app_secret or app_secret == "xxx":
        print("错误: 请先在 .env 中填写 WECHAT_APP_ID 和 WECHAT_APP_SECRET", file=sys.stderr)
        sys.exit(1)

    author = args.author or env.get("WECHAT_AUTHOR", "")
    digest = args.digest or re.sub(r"\s+", " ", md_text[:54]).strip()

    # 检查封面图
    cover_path = Path(args.cover)
    if not cover_path.exists():
        print(f"错误: 封面图不存在: {cover_path}", file=sys.stderr)
        sys.exit(1)

    # 获取 token → 上传封面 → 创建草稿
    print("正在获取 access_token...", file=sys.stderr)
    token = get_access_token(app_id, app_secret)

    print("正在上传封面图...", file=sys.stderr)
    thumb_id = upload_cover(token, str(cover_path))

    print("正在创建草稿...", file=sys.stderr)
    draft_id = create_draft(token, args.title, full_html, thumb_id, author, digest)

    print(f"\n草稿创建成功!", file=sys.stderr)
    print(json.dumps({"media_id": draft_id, "title": args.title}, ensure_ascii=False))


if __name__ == "__main__":
    main()
