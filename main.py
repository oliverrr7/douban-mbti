import re
import time
import random
from typing import Optional, Dict, List
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from bs4 import BeautifulSoup

# 尝试导入 selenium，云端可能没有
try:
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.chrome.service import Service
    from webdriver_manager.chrome import ChromeDriverManager

    SELENIUM_AVAILABLE = True
except ImportError:
    SELENIUM_AVAILABLE = False
    print("⚠️ Selenium 未安装，将使用 requests 模式")

import requests

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class AnalyzeRequest(BaseModel):
    douban_id: str
    deep_scan: bool = False


# ============ 爬虫模块 ============

def fetch_with_requests(url: str) -> str:
    """使用 requests 获取页面（云端备用）"""
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
        'Referer': 'https://www.douban.com/',
    }
    try:
        response = requests.get(url, headers=headers, timeout=15)
        return response.text
    except Exception as e:
        print(f"Requests失败: {e}")
        return ""


def fetch_with_selenium(url: str) -> str:
    """使用 Selenium 获取页面"""
    if not SELENIUM_AVAILABLE:
        return fetch_with_requests(url)

    try:
        chrome_options = Options()
        chrome_options.add_argument('--headless')
        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')
        chrome_options.add_argument('--disable-blink-features=AutomationControlled')
        chrome_options.add_argument('user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36')

        driver = webdriver.Chrome(options=chrome_options)
        driver.get(url)
        time.sleep(2)
        html = driver.page_source
        driver.quit()
        return html
    except Exception as e:
        print(f"Selenium失败: {e}")
        return fetch_with_requests(url)


def fetch_page(douban_id: str, category: str = "movie", start: int = 0) -> str:
    """获取页面"""
    url = f"https://{category}.douban.com/people/{douban_id}/collect?start={start}&sortby=time&rating=all&filter=all&mode=grid"
    print(f"🌐 请求: {url}")

    if SELENIUM_AVAILABLE:
        html = fetch_with_selenium(url)
    else:
        html = fetch_with_requests(url)

    print(f"   获取成功，长度: {len(html)}")
    return html


def parse_movies(html: str) -> List[str]:
    """解析电影标题"""
    if not html or len(html) < 500:
        return []

    soup = BeautifulSoup(html, "html.parser")
    items = soup.find_all("div", class_="item")
    titles = []

    for item in items:
        try:
            title_elem = item.find("em")
            if title_elem:
                title = title_elem.get_text(strip=True)
                if title:
                    titles.append(title)
        except Exception:
            continue

    return titles


def parse_musics(html: str) -> List[str]:
    """解析音乐标题"""
    if not html or len(html) < 500:
        return []

    soup = BeautifulSoup(html, "html.parser")
    items = soup.find_all("div", class_="item")
    titles = []

    for item in items:
        try:
            li = item.find("li")
            if li:
                a_tag = li.find("a")
                if a_tag:
                    title = a_tag.get_text(strip=True)
                    if title and len(title) > 1:
                        titles.append(title)
        except Exception:
            continue

    return titles


def get_movies(douban_id: str, max_pages: int = 5) -> List[str]:
    """获取所有电影"""
    print(f"\n🎬 正在采集电影...")
    all_movies = []

    for page in range(max_pages):
        start = page * 15
        html = fetch_page(douban_id, "movie", start)

        if not html or len(html) < 1000:
            print(f"   第{page + 1}页获取失败")
            break

        movies = parse_movies(html)
        if not movies:
            break

        all_movies.extend(movies)
        print(f"   第{page + 1}页: {len(movies)} 部，累计 {len(all_movies)} 部")

        if len(movies) < 15:
            break

        time.sleep(random.uniform(1, 2))

    print(f"📊 电影总计: {len(all_movies)} 部")
    return all_movies


def get_musics(douban_id: str, max_pages: int = 5) -> List[str]:
    """获取所有音乐"""
    print(f"\n🎵 正在采集音乐...")
    all_musics = []

    for page in range(max_pages):
        start = page * 15
        html = fetch_page(douban_id, "music", start)

        if not html or len(html) < 1000:
            print(f"   第{page + 1}页获取失败")
            break

        musics = parse_musics(html)
        if not musics:
            break

        all_musics.extend(musics)
        print(f"   第{page + 1}页: {len(musics)} 张，累计 {len(all_musics)} 张")

        if len(musics) < 15:
            break

        time.sleep(random.uniform(1, 2))

    print(f"📊 音乐总计: {len(all_musics)} 张")
    return all_musics


# ============ MBTI分析 ============

def analyze_mbti(movies: List[str], musics: List[str]) -> Dict:
    """基于电影和音乐分析MBTI"""

    movie_text = " ".join(movies[:30]).lower()

    # 关键词匹配
    if any(word in movie_text for word in ["家庭", "亲情", "温暖", "治愈", "成长", "父", "母"]):
        mbti = "ISFJ"
        title = "温情脉脉的细节控"
        desc = "你偏爱温暖治愈的作品，注重情感和细节"
    elif any(word in movie_text for word in ["科幻", "未来", "宇宙", "科技", "AI", "机器人"]):
        mbti = "INTJ"
        title = "理性主义审美建筑师"
        desc = "你偏爱科幻和深度思考的作品，追求理性与逻辑"
    elif any(word in movie_text for word in ["爱情", "浪漫", "青春", "心动", "恋爱"]):
        mbti = "ENFP"
        title = "浪漫主义杂食探险家"
        desc = "你偏爱浪漫爱情题材，情感丰富且充满想象力"
    elif any(word in movie_text for word in ["悬疑", "推理", "犯罪", "黑暗", "恐怖"]):
        mbti = "INTP"
        title = "赛博苦行僧"
        desc = "你偏爱悬疑推理，享受解谜和逻辑思考"
    elif any(word in movie_text for word in ["动画", "动漫", "可爱", "童话"]):
        mbti = "INFP"
        title = "理想主义造梦师"
        desc = "你内心住着一个孩子，相信美好和纯粹"
    else:
        mbti = "ISFP"
        title = "艺术型审美探索者"
        desc = "你有着独特的艺术品味，追求美与真实"

    movie_sample = "、".join(movies[:15]) if movies else "暂无"
    music_sample = "、".join(musics[:10]) if musics else "暂无"

    return {
        "mbti": mbti,
        "title": title,
        "one_liner": f"基于 {len(movies)} 部电影和 {len(musics)} 张音乐的分析，{desc}",
        "dimensions": {
            "i_e": {"type": "I", "score": 70, "description": "内向偏好，享受独处"},
            "s_n": {"type": "S", "score": 65, "description": "注重实际感受"},
            "t_f": {"type": "F", "score": 80, "description": "情感驱动决策"},
            "j_p": {"type": "J", "score": 60, "description": "喜欢有序规划"}
        },
        "statistics": {
            "movies_count": len(movies),
            "musics_count": len(musics)
        },
        "movie_analysis": f"观影 {len(movies)} 部，包括：{movie_sample[:200]}...",
        "music_analysis": f"收听 {len(musics)} 张音乐，包括：{music_sample[:150]}...",
        "personality_portrait": f"你的品味显示你是一个{desc}的人。你倾向于选择能引发情感共鸣的作品，注重作品中的温度和细节。"
    }


# ============ 前端页面（手机优化版） ============

HTML_PAGE = """
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=yes">
    <title>豆瓣书影音MBTI - 你的品味是什么人格</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
            padding: 16px;
        }
        .container { max-width: 500px; margin: 0 auto; }
        .card {
            background: white;
            border-radius: 28px;
            padding: 28px 20px;
            box-shadow: 0 20px 60px rgba(0,0,0,0.3);
            text-align: center;
        }
        h1 {
            font-size: 26px;
            margin-bottom: 6px;
            background: linear-gradient(135deg, #667eea, #764ba2);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            background-clip: text;
        }
        .sub {
            color: #888;
            margin-bottom: 24px;
            font-size: 13px;
        }
        input {
            width: 100%;
            padding: 14px 16px;
            border: 2px solid #e8e8e8;
            border-radius: 16px;
            font-size: 16px;
            margin-bottom: 16px;
            transition: all 0.2s;
            -webkit-appearance: none;
        }
        input:focus {
            outline: none;
            border-color: #764ba2;
        }
        button {
            width: 100%;
            padding: 14px;
            background: linear-gradient(135deg, #667eea, #764ba2);
            color: white;
            border: none;
            border-radius: 16px;
            font-size: 17px;
            font-weight: 600;
            cursor: pointer;
            transition: transform 0.1s;
        }
        button:active {
            transform: scale(0.98);
        }
        .checkbox {
            display: flex;
            align-items: center;
            justify-content: center;
            gap: 8px;
            margin: 12px 0;
            font-size: 14px;
            color: #666;
        }
        .loading {
            text-align: center;
            padding: 40px 20px;
            display: none;
        }
        .spinner {
            width: 44px;
            height: 44px;
            border: 3px solid #f3f3f3;
            border-top: 3px solid #764ba2;
            border-radius: 50%;
            animation: spin 0.8s linear infinite;
            margin: 0 auto 12px;
        }
        @keyframes spin {
            0% { transform: rotate(0deg); }
            100% { transform: rotate(360deg); }
        }
        .result {
            margin-top: 24px;
            padding: 20px;
            background: #f8f9fa;
            border-radius: 20px;
            text-align: left;
            display: none;
        }
        .mbti-badge {
            display: inline-block;
            background: linear-gradient(135deg, #667eea, #764ba2);
            color: white;
            padding: 6px 20px;
            border-radius: 40px;
            font-weight: bold;
            font-size: 28px;
            margin-bottom: 12px;
        }
        .stat-box {
            display: flex;
            justify-content: space-around;
            margin: 20px 0;
            text-align: center;
        }
        .stat-number {
            font-size: 32px;
            font-weight: bold;
            color: #764ba2;
        }
        .stat-label {
            font-size: 12px;
            color: #999;
        }
        .dimension-grid {
            display: grid;
            grid-template-columns: repeat(2, 1fr);
            gap: 10px;
            margin: 20px 0;
        }
        .dimension-card {
            background: white;
            padding: 12px 8px;
            border-radius: 14px;
            text-align: center;
            box-shadow: 0 1px 3px rgba(0,0,0,0.08);
        }
        .dimension-letter {
            font-size: 22px;
            font-weight: bold;
            color: #764ba2;
        }
        .section {
            margin: 14px 0;
            padding: 14px;
            background: white;
            border-radius: 14px;
        }
        .section h4 {
            color: #764ba2;
            margin-bottom: 8px;
            font-size: 15px;
        }
        .section p {
            font-size: 13px;
            line-height: 1.5;
            color: #444;
            word-break: break-word;
        }
        .tip {
            font-size: 11px;
            color: #aaa;
            margin-top: 20px;
            line-height: 1.4;
        }
        .error {
            color: #e74c3c;
            font-size: 14px;
            padding: 16px;
        }
        @media (max-width: 480px) {
            .card { padding: 20px 16px; }
            h1 { font-size: 24px; }
            .mbti-badge { font-size: 24px; }
            .stat-number { font-size: 28px; }
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="card">
            <h1>🎬 豆瓣书影音MBTI</h1>
            <p class="sub">AI翻遍你的书影音记录，看穿你的品味人格</p>

            <input type="text" id="doubanId" placeholder="豆瓣ID或个人主页链接" value="">

            <div class="checkbox">
                <input type="checkbox" id="deepScan">
                <label>🔍 深度扫描（采集更多记录）</label>
            </div>

            <button onclick="analyze()">✨ 开始鉴定</button>

            <div class="loading" id="loading">
                <div class="spinner"></div>
                <p>正在翻看你的书影音记录...</p>
                <p style="font-size:12px; color:#aaa; margin-top:8px;">请稍等，正在分析你的品味</p>
            </div>

            <div class="result" id="result"></div>

            <div class="tip">
                💡 打开豆瓣App → 我的 → 个人主页 → URL中的数字或英文即为ID<br>
                📱 示例：douban.com/people/ahbei/ 中的 "ahbei"<br>
                🔒 需要对方的主页和书影音标记为公开状态
            </div>
        </div>
    </div>

    <script>
        async function analyze() {
            let doubanId = document.getElementById('doubanId').value.trim();
            if (!doubanId) {
                alert('请输入豆瓣ID');
                return;
            }

            const match = doubanId.match(/people\\/([^\\/?]+)/);
            if (match) doubanId = match[1];

            const deepScan = document.getElementById('deepScan').checked;

            document.getElementById('loading').style.display = 'block';
            document.getElementById('result').style.display = 'none';
            document.querySelector('button').disabled = true;

            try {
                const response = await fetch('/analyze', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        douban_id: doubanId,
                        deep_scan: deepScan
                    })
                });

                const data = await response.json();
                displayResult(data);
            } catch (err) {
                document.getElementById('result').innerHTML = '<div class="error">请求失败：' + err.message + '</div>';
                document.getElementById('result').style.display = 'block';
            } finally {
                document.getElementById('loading').style.display = 'none';
                document.querySelector('button').disabled = false;
            }
        }

        function displayResult(data) {
            const resultDiv = document.getElementById('result');

            if (data.mbti === 'NO_DATA' || !data.mbti) {
                resultDiv.innerHTML = '<div style="text-align:center;"><h3 style="color:#764ba2;">暂无数据</h3><p>' + (data.one_liner || '无法获取到公开书影音记录，请确认豆瓣ID正确且主页为公开状态') + '</p></div>';
                resultDiv.style.display = 'block';
                return;
            }

            let html = '<div style="text-align:center;"><div class="mbti-badge">' + (data.mbti || '???') + '</div></div>';
            html += '<h2 style="text-align:center; margin:8px 0; font-size:20px;">' + (data.title || '') + '</h2>';
            html += '<p style="text-align:center; color:#666; font-size:13px; margin-bottom:16px;">' + (data.one_liner || '') + '</p>';

            if (data.statistics) {
                html += '<div class="stat-box">' +
                            '<div><div class="stat-number">' + (data.statistics.movies_count || 0) + '</div><div class="stat-label">电影</div></div>' +
                            '<div><div class="stat-number">' + (data.statistics.musics_count || 0) + '</div><div class="stat-label">音乐</div></div>' +
                        '</div>';
            }

            if (data.dimensions) {
                html += '<div class="dimension-grid">';
                const dims = ['i_e', 's_n', 't_f', 'j_p'];
                dims.forEach(dim => {
                    const d = data.dimensions[dim];
                    if (d) {
                        html += '<div class="dimension-card">' +
                                    '<div class="dimension-letter">' + (d.type || dim.toUpperCase()) + '</div>' +
                                    '<div style="font-size:13px;">' + (d.score || 50) + '%</div>' +
                                    '<small style="color:#999; font-size:10px;">' + (d.description || '') + '</small>' +
                                '</div>';
                    }
                });
                html += '</div>';
            }

            const sections = [
                {key: 'movie_analysis', title: '🎬 观影品味画像'},
                {key: 'music_analysis', title: '🎵 音乐品味画像'},
                {key: 'personality_portrait', title: '🎭 深度人格画像'}
            ];

            sections.forEach(s => {
                const content = data[s.key];
                if (content && content !== '暂无' && content !== '') {
                    html += '<div class="section"><h4>' + s.title + '</h4><p>' + content + '</p></div>';
                }
            });

            resultDiv.innerHTML = html;
            resultDiv.style.display = 'block';
        }
    </script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
async def root():
    return HTML_PAGE


@app.post("/analyze")
async def analyze(request: AnalyzeRequest):
    """分析接口"""
    max_pages = 10 if request.deep_scan else 5

    movies = get_movies(request.douban_id, max_pages)
    musics = get_musics(request.douban_id, max_pages)

    if not movies and not musics:
        return {
            "mbti": "NO_DATA",
            "one_liner": "无法获取到该用户的公开书影音记录。请确认豆瓣ID正确且用户主页设置为公开。"
        }

    result = analyze_mbti(movies, musics)
    return result


if __name__ == "__main__":
    import uvicorn
    import os

    port = int(os.environ.get("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)