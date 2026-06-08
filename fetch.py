import os
import re
import requests
from datetime import datetime
from bs4 import BeautifulSoup

# 配置项
LIST_URL = "https://www.bbc.co.uk/learningenglish/chinese/features/take-away-english"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

# 记忆文件：用来记录上一次成功下载的 PDF 链接或文件名
HISTORY_FILE = "/root/bbclearning/download_history.txt"
# [可选配置] 建议直接改成你的 TinyFileManager 或 Nginx 下载目录，例如 "/var/www/html/downloads"
SAVE_DIR = "./"

def get_last_downloaded():
    """读取上一次成功下载的记录"""
    if os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            return f.read().strip()
    return ""

def save_downloaded_record(content):
    """保存当前下载的记录，防止下次重复"""
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        f.write(content)

def download_official_pdf():
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 开始检查 BBC 更新...")

    # 1. 访问列表页
    try:
        res = requests.get(LIST_URL, headers=HEADERS, timeout=15)
        res.raise_for_status()
    except Exception as e:
        print(f"访问列表页失败: {e}")
        return

    soup = BeautifulSoup(res.text, 'html.parser')

    # 2. 定位最新一篇文章的详情页链接
    latest_a = soup.find('div', class_='text')
    if latest_a and latest_a.find('a'):
        detail_path = latest_a.find('a')['href']
    else:
        links = soup.find_all('a', href=re.compile(r'/take-away-english/ep-'))
        if links:
            detail_path = links[0]['href']
        else:
            print("未能定位到最新文章链接，请检查页面结构")
            return

    detail_url = f"https://www.bbc.co.uk{detail_path}"

    # 3. 访问详情页
    try:
        detail_res = requests.get(detail_url, headers=HEADERS, timeout=15)
        detail_res.raise_for_status()
    except Exception as e:
        print(f"访问详情页失败: {e}")
        return

    detail_soup = BeautifulSoup(detail_res.text, 'html.parser')

    # 4. 解析官方 PDF 的直链
    pdf_link_node = detail_soup.find('a', href=re.compile(r'_attachments/.*\.pdf$'))
    if not pdf_link_node:
        pdf_link_node = detail_soup.find('a', class_='download', text=re.compile(r'(PDF|text|下载)', re.I))

    if not pdf_link_node:
        print("未能在详情页中找到 PDF 下载链接")
        return

    pdf_url = pdf_link_node['href']
    if pdf_url.startswith('/'):
        pdf_url = f"https://www.bbc.co.uk{pdf_url}"

    # 🌟 【核心逻辑：去重检查】
    # 将当前找到的 PDF 链接与上一次下载的链接进行比对
    last_downloaded = get_last_downloaded()
    if pdf_url == last_downloaded:
        print("☕ 检查完毕：当前最新内容与上一次抓取一致，无新更新。跳过下载。")
        return

    print(f"🆕 发现新内容！准备开始下载。")

    # 🌟 【核心逻辑：动态生成带日期的文件名】
    # 原文件名类似: bbc_tae_xxx.pdf
    original_name = pdf_url.split('/')[-1]
    name_without_ext, ext = os.path.splitext(original_name)

    # 获取今天的日期，格式为月日 (例如: 0604)
    today_str = datetime.now().strftime("%m%d")
    new_filename = f"{name_without_ext}_{today_str}{ext}"

    save_path = os.path.join(SAVE_DIR, new_filename)

    # 5. 执行下载
    try:
        print(f"正在下载并保存为: {new_filename} ...")
        pdf_res = requests.get(pdf_url, headers=HEADERS, timeout=30)
        pdf_res.raise_for_status()

        with open(save_path, 'wb') as f:
            f.write(pdf_res.content)

        print(f"🎉 成功保存最新 PDF 至: {save_path}")

        # 成功后，更新历史记录文件，确保下次不会重复下载
        save_downloaded_record(pdf_url)

    except Exception as e:
        print(f"下载文件时发生错误: {e}")

if __name__ == "__main__":
    download_official_pdf()
