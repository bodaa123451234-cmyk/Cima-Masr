"""Sample catalog, inserted once when the series collection is empty (startup + seed.py)."""

from datetime import datetime, timedelta, timezone

from lib.db import db
from models.catalog import Episode, Series

VIDEOS = [
    "https://videos.pexels.com/video-files/4434242/4434242-sd_540_960_24fps.mp4",
    "https://videos.pexels.com/video-files/7565438/7565438-sd_540_960_25fps.mp4",
    "https://interactive-examples.mdn.mozilla.net/media/cc0-videos/flower.mp4",
    "https://interactive-examples.mdn.mozilla.net/media/cc0-videos/friday.mp4",
    "https://www.w3schools.com/html/mov_bbb.mp4",
    "https://test-videos.co.uk/vids/bigbuckbunny/mp4/h264/720/Big_Buck_Bunny_720_10s_1MB.mp4",
    "https://download.samplelib.com/mp4/sample-5s.mp4",
]

U = "?crop=entropy&cs=srgb&fm=jpg&ixlib=rb-4.1.0&q=85&w=800"
P = "?auto=compress&cs=tinysrgb&h=1200&w=800&fit=crop"

SAMPLE = [
    dict(title="بنت السلطان", title_en="The Sultan's Daughter", category="egyptian", is_featured=True, is_trending=True, is_vip=True,
         description="ابنة تاجر فقير تكتشف أنها الوريثة الشرعية لعائلة السلطان، وتبدأ رحلة استعادة حقها.",
         description_en="A poor merchant's daughter discovers she is the true heir of the Sultan family and fights to reclaim her name.",
         poster_url="https://images.unsplash.com/photo-1704998290274-80eb18c4ed70" + U),
    dict(title="انتقام الأميرة", title_en="The Princess's Revenge", category="revenge", is_featured=True, is_trending=True,
         description="بعد خيانة زوجها، تعود بهوية جديدة لتنتقم من كل من ظلمها.",
         description_en="Betrayed by her husband, she returns with a new identity to take revenge on everyone who wronged her.",
         poster_url="https://images.unsplash.com/photo-1610217871757-4fb9a3404187" + U),
    dict(title="ظلال القاهرة", title_en="Cairo Shadows", category="revenge", is_trending=True, is_vip=True,
         description="محقق شاب يطارد عصابة غامضة في شوارع القاهرة القديمة ليلاً.",
         description_en="A young detective hunts a mysterious gang through old Cairo's streets at night.",
         poster_url="https://images.pexels.com/photos/28302225/pexels-photo-28302225.jpeg" + P),
    dict(title="سر العائلة", title_en="The Family Secret", category="family",
         description="وصية الجد تكشف سراً قديماً يقلب حياة العائلة رأساً على عقب.",
         description_en="Grandfather's will reveals an old secret that turns the family's life upside down.",
         poster_url="https://images.pexels.com/photos/34490148/pexels-photo-34490148.jpeg" + P),
    dict(title="حب في الأقصر", title_en="Love in Luxor", category="romance", is_featured=True,
         description="مرشدة سياحية ومهندس آثار يقعان في الحب وسط معابد الأقصر.",
         description_en="A tour guide and an archaeologist fall in love among the temples of Luxor.",
         poster_url="https://images.unsplash.com/photo-1568321612301-4b8748efb01b" + U),
    dict(title="الزوجة الثانية", title_en="The Second Wife", category="egyptian", is_trending=True,
         description="زواج سري يهدد بتدمير إمبراطورية رجل أعمال شهير.",
         description_en="A secret marriage threatens to destroy a famous tycoon's empire.",
         poster_url="https://images.pexels.com/photos/21316136/pexels-photo-21316136.jpeg" + P),
    dict(title="الوريثة المجهولة", title_en="The Unknown Heiress", category="egyptian", is_vip=True,
         description="خادمة بسيطة في قصر كبير تكتشف أنها ابنة صاحب القصر المفقودة.",
         description_en="A humble maid in a grand palace learns she is the owner's long-lost daughter.",
         poster_url="https://images.unsplash.com/photo-1532171875345-9712d9d4f65a" + U),
    dict(title="ليلة الحساب", title_en="Night of Reckoning", category="revenge",
         description="عشر سنوات في السجن ظلماً… والآن حان وقت الحساب.",
         description_en="Ten years in prison for a crime he didn't commit… now it's time for reckoning.",
         poster_url="https://images.pexels.com/photos/31420645/pexels-photo-31420645.jpeg" + P),
    dict(title="قلب من ذهب", title_en="Heart of Gold", category="comedy",
         description="صاحب محل ذهب طيب القلب يقع في مواقف كوميدية مع جيرانه في الحارة.",
         description_en="A kind-hearted goldsmith gets into hilarious situations with his alley neighbours.",
         poster_url="https://images.unsplash.com/photo-1506863530036-1efeddceb993" + U),
]

EP_TITLES = [("البداية", "The Beginning"), ("الصدمة", "The Shock"), ("المواجهة", "Confrontation"),
             ("السر", "The Secret"), ("الخيانة", "Betrayal"), ("القرار", "The Decision")]


async def seed_if_empty() -> bool:
    if await db.series.count_documents({}) > 0:
        return False
    base = datetime.now(timezone.utc)
    vi = 0
    for i, data in enumerate(SAMPLE):
        s = Series(**data, created_at=base - timedelta(days=i * 3))
        await db.series.insert_one(s.model_dump())
        n_eps = 6 if i % 2 == 0 else 5
        for n in range(1, n_eps + 1):
            ar, en = EP_TITLES[(n - 1) % len(EP_TITLES)]
            ep = Episode(series_id=s.id, number=n, title=f"{ar} | {en}",
                         description=data["description"], video_url=VIDEOS[vi % len(VIDEOS)],
                         likes=(97 * (i + 1) * (7 - n)) % 900 + 40)
            vi += 1
            await db.episodes.insert_one(ep.model_dump())
    return True
