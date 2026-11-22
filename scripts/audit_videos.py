"""Read-only public metadata check. Does not claim to review the video content."""
import argparse
import json
import time
from datetime import datetime, timezone
from difflib import SequenceMatcher
from pathlib import Path
import re
import httpx

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'backend/modules/learning/data'
HEADERS={
    'User-Agent':'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36',
    'Referer':'https://www.bilibili.com/',
}


def normalized(text):
    return re.sub(r'[^\w]','',text).lower()


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--limit',type=int,default=200)
    parser.add_argument('--force',action='store_true')
    args=parser.parse_args()
    videos=json.loads((DATA/'bilibili_finance_learning_videos_all.json').read_text())
    path=DATA/'video_audit.json'
    audit=json.loads(path.read_text()) if path.exists() else {}
    for video in videos[:args.limit]:
        if not args.force and audit.get(video['bvid'],{}).get('status')=='metadata_match':
            continue
        checked=datetime.now(timezone.utc).isoformat()
        try:
            r=httpx.get('https://api.bilibili.com/x/web-interface/view',params={'bvid':video['bvid']},headers=HEADERS,timeout=10)
            r.raise_for_status();value=r.json()
            if value['code']==0:
                data=value['data']
                title=data['title']
                similarity=SequenceMatcher(None,normalized(video['title']),normalized(title)).ratio()
                audit[video['bvid']]=dict(status='metadata_match' if similarity>=.55 else 'metadata_mismatch',checked_at=checked,
                    actual_title=title,actual_creator=data.get('owner',{}).get('name'),actual_duration=data.get('duration'),
                    published_at=datetime.fromtimestamp(data['pubdate'],timezone.utc).isoformat(),
                    note='平台元数据核对；主题、摘要和适宜性仍需人工观看审校。',similarity=round(similarity,3))
            elif value['code'] in (-404,62002):
                audit[video['bvid']]=dict(status='unavailable',checked_at=checked,note=f"平台返回不可用状态 {value['code']}，已退出推荐目录。")
            else:
                audit[video['bvid']]=dict(status='unconfirmed',checked_at=checked,note='平台未返回可核查元数据，待人工检查。')
                if value['code'] in (-412,-403,-509):break
        except (httpx.HTTPError,ValueError,KeyError,TypeError):
            audit[video['bvid']]=dict(status='unconfirmed',checked_at=checked,note='网络或平台访问受限，未确认可用性，待人工检查。')
            print('平台无法访问，停止批量检查。')
            break
        print(video['bvid'],audit[video['bvid']]['status'],flush=True)
        time.sleep(.8)
    path.write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')
    print('记录',len(audit),'项；没有自动判定内容适宜性。')


if __name__=='__main__':main()
