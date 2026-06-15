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

HISTORY_FILE = "/root/bbclearning/download_history.txt"
SAVE_DIR = "./"  # 可以改为你的 TinyFileManager 或 Nginx 下载目录

def get_downloaded_history():
    """读取所有已下载过的历史链接列表"""
    if os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            return [line.strip() for line in f.readlines() if line.strip()]
    return []

def append_to_history(url):
    """将新下载成功的链接追加到历史记录中"""
    with open(HISTORY_FILE, "a", encoding="utf-8") as f:
        f.write(url + "\n")

def download_pdf_from_detail(detail_url):
    """访问文章详情页并下载官方 PDF"""
    try:
        detail_res = requests.get(detail_url, headers=HEADERS, timeout=15)
        detail_res.raise_for_status()
    except Exception as e:
        print(f"   ❌ 访问详情页失败 {detail_url}: {e}")
        return False

    detail_soup = BeautifulSoup(detail_res.text, 'html.parser')
    
    # 解析官方 PDF 直链
    pdf_link_node = detail_soup.find('a', href=re.compile(r'_attachments/.*\.pdf$'))
    if not pdf_link_node:
        pdf_link_node = detail_soup.find('a', class_='download', text=re.compile(r'(PDF|text|下载)', re.I))

    if not pdf_link_node:
        print(f"   ⚠️ 未能在页面中找到 PDF 下载链接: {detail_url}")
        return False

    pdf_url = pdf_link_node['href']
    if pdf_url.startswith('/'):
        pdf_url = f"https://www.bbc.co.uk{pdf_url}"

    # 动态生成带日期的文件名
    original_name = pdf_url.split('/')[-1]
    name_without_ext, ext = os.path.splitext(original_name)
    today_str = datetime.now().strftime("%m%d")
    new_filename = f"{name_without_ext}_{today_str}{ext}"
    save_path = os.path.join(SAVE_DIR, new_filename)

    try:
        print(f"   ⬇️ 正在下载: {new_filename} ...")
        pdf_res = requests.get(pdf_url, headers=HEADERS, timeout=30)
        pdf_res.raise_for_status()
        
        with open(save_path, 'wb') as f:
            f.write(pdf_res.content)
            
        print(f"   🎉 成功保存至: {save_path}")
        return True
    except Exception as e:
        print(f"   ❌ 下载文件失败: {e}")
        return False

def main():
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 开始增量扫描 BBC 更新...")
    
    try:
        res = requests.get(LIST_URL, headers=HEADERS, timeout=15)
        res.raise_for_status()
    except Exception as e:
        print(f"访问列表页失败: {e}")
        return

    soup = BeautifulSoup(res.text, 'html.parser')
    
    # 1. 抓取当前页面上所有的文章详情链接
    # 结合之前两种选择器，确保抓取完整
    article_links = []
    
    # 方法 A: 从 div.text 结构中找
    for div in soup.find_all('div', class_='text'):
        a_tag = div.find('a')
        if a_tag and a_tag.get('href') and '/take-away-english/ep-' in a_tag['href']:
            article_links.append(a_tag['href'])
            
    # 方法 B: 兜底盲扫所有匹配的 a 标签并去重
    for a_tag in soup.find_all('a', href=re.compile(r'/take-away-english/ep-')):
        href = a_tag['href']
        if href not in article_links:
            article_links.append(href)

    if not article_links:
        print("未能在列表页找到任何文章链接，请检查网络或 BBC 页面结构。")
        return

    # 2. 获取历史记录
    history = get_downloaded_history()
    
    # 🌟 核心：将列表翻转（从最老的一篇开始往最新的扫描）
    article_links.reverse()
    
    new_downloads_count = 0
    print(f"共扫描到本页有 {len(article_links)} 篇文章，开始比对历史记录...")

    for path in article_links:
        full_detail_url = f"https://www.bbc.co.uk{path}"
        
        # 如果已经下过了，直接跳过
        if full_detail_url in history:
            continue
            
        # 如果是新文章，执行下载
        print(f"🔎 发现未下载的新文章: {full_detail_url}")
        success = download_pdf_from_detail(full_detail_url)
        if success:
            append_to_history(full_detail_url)
            new_downloads_count += 1

    if new_downloads_count == 0:
        print("☕ 检查完毕：本地已经是最新，没有需要补抓的文章。")
    else:
        print(f"✅ 本次运行结束，共成功补抓了 {new_downloads_count} 篇最新的文章！")

if __name__ == "__main__":
    main()
