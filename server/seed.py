"""生成演示数据：6 本占位书，每本若干章（内容为程序生成的占位文本，无版权）。"""
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.db import Base, SessionLocal, engine
from app.models import Book, Chapter, User
from app.security import hash_password
from app.txt_import import gen_chapter_content

DEMO_EMAIL = "demo@demo.com"
DEMO_PASS = "demo1234"

BOOKS = [
    ("雨巷灯影", "沈砚", "悬疑", ["推理", "民国", "单元剧"], 28),
    ("长夜行舟", "顾白", "玄幻", ["热血", "升级流"], 32),
    ("第七次搬家", "林小满", "都市", ["治愈", "现实向"], 20),
    ("星港失物招领", "K.O.", "科幻", ["科幻", "轻松"], 24),
    ("青楼十二钗", "柳三变", "古言", ["宫斗", "权谋"], 26),
    ("暴雪的第七天", "陆沉", "悬疑", ["无限流", "惊悚"], 18),
]

INTROS = {
    "雨巷灯影": "雨夜的城西，一间当铺被翻了个底朝天。来报案的女人没打伞，头发湿透了，眼睛却亮得反常。",
    "长夜行舟": "少年在渡口捡到一柄断剑，剑上刻着三百年前的名字——他自己的名字。",
    "第七次搬家": "她数着自己搬过的第七个出租屋，把最后一只纸箱放下，才发现墙角已经有人住过。",
    "星港失物招领": "星港第七区的失物招领处，收的不是东西，是人。",
    "青楼十二钗": "十二个姑娘，十二种筹码，谁都以为自己是执棋的人。",
    "暴雪的第七天": "雪下了七天，楼里的人一个接一个消失，而电梯每天准时在凌晨三点停到负一层。",
}

CH_TITLES = ["夜雨", "来客", "话别", "旧事", "刀光", "回声", "灯下", "归途", "断弦", "雪停"]


def main():
    Base.metadata.create_all(engine)
    db = SessionLocal()
    try:
        if db.query(Book).count() > 0:
            print("already seeded, skip")
            return
        if not db.query(User).filter_by(email=DEMO_EMAIL).first():
            db.add(User(email=DEMO_EMAIL, nickname="演示用户",
                        pw_hash=hash_password(DEMO_PASS)))
        random.seed(20261214)
        for title, author, cat, tags, n in BOOKS:
            b = Book(title=title, author=author, category=cat,
                     intro=INTROS.get(title, ""), tags=",".join(tags),
                     status=random.choice(["连载", "完结"]),
                     heat=random.randint(1000, 99999), free=True)
            db.add(b)
            db.flush()
            words = 0
            for i in range(1, n + 1):
                body = gen_chapter_content(f"第{i}章")
                words += len(body)
                db.add(Chapter(
                    book_id=b.id, idx=i,
                    title=f"第{i}章 {random.choice(CH_TITLES)}",
                    content=body, word_count=len(body)))
            b.word_count = words
        db.commit()
        print(f"seeded {len(BOOKS)} books")
        print(f"demo account: {DEMO_EMAIL} / {DEMO_PASS}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
