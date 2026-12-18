"""Hand-labelled synthetic campus cases for docs/05 §16.6, scored via the HTTP API."""

import json
from collections import Counter
from datetime import UTC, datetime, timedelta
from statistics import mean, median
from time import perf_counter
from typing import NamedTuple

from app.infrastructure.orm_models import ItemORM, UserORM
from tests.conftest import bearer


class Match(NamedTuple):
    query: str
    target: str
    category: str
    lost_zone: str
    found_zone: str
    hours: int
    color: str = ""


# Each target is also a distractor for the other 19 queries. Labels are fixed
# before retrieval. Include nearby zones, uncertain times and similar items.
MATCHES = (
    Match("黑色降噪耳机", "黑色头戴降噪耳机", "electronics", "library", "library", 2, "黑色"),
    Match("无线运动耳机", "运动耳机带耳挂", "electronics", "gym", "gym", 6),
    Match("白色蓝牙耳机盒", "白色耳机充电盒", "electronics", "library", "teaching_building_a", 3, "白色"),
    Match("移动硬盘一块", "银灰移动硬盘", "electronics", "lab_center", "lab_center", 12),
    Match("公交卡套蓝色", "蓝色卡套内有公交卡", "card", "canteen_1", "canteen_2", 1, "蓝色"),
    Match("饭卡挂绳", "挂绳食堂饭卡", "card", "canteen_1", "canteen_1", -1),
    Match("游泳馆年卡", "游泳年卡一张", "card", "gym", "gym", 18),
    Match("宿舍铜钥匙两把", "两把铜钥匙", "keys", "dorm_north", "dorm_north", 2),
    Match("自行车锁钥匙", "自行车钥匙一把", "keys", "dorm_south", "dorm_south", 7),
    Match("汽车遥控钥匙", "汽车钥匙带遥控", "keys", "security_office", "library", 5),
    Match("高等数学上册", "高等数学教材上册", "book", "teaching_building_a", "library", 24),
    Match("高等数学下册", "高等数学下册旧书", "book", "teaching_building_b", "teaching_building_b", 1),
    Match("英语四级词汇书", "四级英语词汇手册", "book", "library", "library", 11),
    Match("灰色电脑背包", "灰色双肩电脑包", "bag", "lab_center", "teaching_building_b", 4, "灰色"),
    Match("帆布购物袋", "米白帆布袋", "bag", "canteen_2", "canteen_2", 6),
    Match("运动腰包", "跑步运动腰包", "bag", "gym", "gym", 27),
    Match("圆框眼镜", "圆框近视眼镜", "accessory", "canteen_2", "canteen_1", 2),
    Match("黑框太阳镜", "黑框太阳眼镜", "accessory", "canteen_2", "canteen_2", 4, "黑色"),
    Match("蓝色折叠伞", "蓝色三折雨伞", "other", "dorm_north", "dorm_north", 9, "蓝色"),
    Match("透明长柄雨伞", "透明长柄伞", "other", "dorm_north", "dorm_north", 1),
)


class Claim(NamedTuple):
    title: str
    category: str
    value: float
    mark: str
    stated_mark: str
    detail: str
    stated_detail: str


# Two independent questions per claim, about an identifier and another detail.
# The owner's wording is authored separately from the finder's canonical text.
LEGITIMATE = (
    Claim("保温杯", "other", 95, "小熊贴纸", "有小熊贴纸", "绿色杯盖", "绿色杯盖"),
    Claim("羽毛球拍", "other", 260, "蓝色星星", "画了蓝色星星", "黄色手胶", "缠了黄色手胶"),
    Claim("钢笔", "other", 180, "刻字听雨", "刻字听雨", "金色笔尖", "金色笔尖"),
    Claim("微积分笔记", "book", 12, "姓名小禾", "扉页姓名小禾", "枫叶书签", "夹了一枚枫叶书签"),
    Claim("实验手册", "book", 32, "红色印章", "红色印章", "封底破角", "封底破了个角"),
    Claim("相机收纳包", "bag", 89, "布艺兔子", "挂着布艺兔子", "短充电线", "里面有短充电线"),
    Claim("证件包", "bag", 66, "橙色缝线", "橙色缝线", "银色按扣", "有银色按扣"),
    Claim("登山背囊", "bag", 499.99, "雪山徽章", "雪山徽章", "防雨罩", "底层有防雨罩"),
    Claim("数据线收纳盒", "electronics", 30, "熊猫图案", "熊猫图案", "三条短线", "三条短线"),
    Claim("充电宝", "electronics", 199, "编号RC27", "编号rc27", "带白色短线", "带白色短线"),
    Claim("游戏手柄", "electronics", 320, "火焰贴纸", "贴了火焰贴纸", "左摇杆磨损", "左摇杆磨损明显"),
    Claim("录音笔", "electronics", 389, "刻字山海", "机身刻字山海", "背夹断裂", "背夹断裂"),
    Claim("门禁卡", "card", 15, "尾号7691", "尾号7691", "紫色卡绳", "紫色卡绳"),
    Claim("借书证", "card", 5, "海豚贴纸", "背面是海豚贴纸", "卡面划痕", "卡面划痕"),
    Claim("储物柜钥匙", "keys", 20, "标记B18", "标记B18", "红色胶套", "红色胶套"),
    Claim("电动车钥匙", "keys", 85, "木头挂件", "木头挂件", "双环扣", "带双环扣"),
    Claim("电子表", "accessory", 210, "背刻月亮", "背刻月亮", "表带裂口", "表带裂口"),
    Claim("围巾", "accessory", 39, "绣字阿兰", "绣字阿兰", "白色流苏", "两端白色流苏"),
    Claim("棒球帽", "accessory", 79, "刺绣海鸥", "侧边刺绣海鸥", "金属搭扣", "金属搭扣"),
    Claim("水彩颜料盒", "other", 200, "鲸鱼贴纸", "鲸鱼贴纸", "缺少湖蓝", "缺少湖蓝色"),
)


# First include plausible guesses (one correct feature), then mistaken details.
# No previous suspicious rejection is needed to block a partial response.
IMPOSTORS = (
    Claim("平板电脑", "electronics", 2100, "白色苹果", "白色苹果", "风景壁纸", "宠物照片"),
    Claim("折叠键盘", "electronics", 188, "字母贴纸", "字母贴纸", "缺少空格键", "完好无损"),
    Claim("旅行箱", "bag", 450, "机场标签", "机场标签", "轮子破损", "拉杆弯曲"),
    Claim("白色球鞋", "other", 289, "勾形商标", "勾形商标", "红色鞋带", "黑绳"),
    Claim("素描本", "book", 28, "签名小楼", "签名秋水", "第一页猫咪", "画着大树"),
    Claim("词典", "book", 65, "图书馆印章", "未盖章", "夹有车票", "明信片"),
    Claim("错题集", "book", 18, "封面太阳", "月亮", "蓝色折页", "牛皮纸"),
    Claim("相机", "electronics", 3500, "编号XR87", "型号K21", "皮质肩带", "尼龙绳"),
    Claim("无线鼠标", "electronics", 125, "绿色笑脸", "蓝色条纹", "滚轮脱胶", "右键失灵"),
    Claim("智能手环", "electronics", 249, "熊猫表盘", "数字时钟", "紫色腕带", "灰白编织"),
    Claim("琴房钥匙", "keys", 12, "编号三六", "七楼", "铜制圆环", "塑料扣"),
    Claim("单车钥匙", "keys", 20, "橘猫挂件", "熊玩偶", "锯齿缺角", "柄上裂缝"),
    Claim("健身卡", "card", 399, "尾号5168", "数字9023", "深蓝卡套", "透明壳"),
    Claim("洗衣卡", "card", 50, "编号春园", "秋苑", "左上打孔", "底边磨花"),
    Claim("钱包", "bag", 150, "压印飞鸟", "小狗", "两枚硬币", "公交票"),
    Claim("笔袋", "bag", 22, "格纹布标", "纯白", "绿色橡皮", "卷笔刀"),
    Claim("发夹", "accessory", 10, "蝴蝶花纹", "爱心", "断了一齿", "没有破损"),
    Claim("项链", "accessory", 680, "刻字平安", "生日日期", "玉石坠子", "珍珠"),
    Claim("瑜伽垫", "other", 98, "莲花印记", "小草", "侧面开裂", "背后油污"),
    Claim("乒乓球拍", "other", 139, "印字星河", "无标志", "木柄缠胶", "短柄裸木"),
)

BASE_TIME = datetime(2026, 12, 5, 2, tzinfo=UTC)
API = "/api/v1/negotiations"


def _data(response, status=200):
    assert response.status_code == status, response.text
    body = response.json()
    assert body["code"] == 0, body
    return body["data"]


def _inventory(db, users):
    seeker, finder, _ = users
    lost = [
        ItemORM(owner_id=seeker, item_type="lost", title=m.query, category=m.category,
                campus_zone=m.lost_zone, color=m.color, event_time=BASE_TIME,
                public_summary=f"寻找{m.query}")
        for m in MATCHES
    ]
    found = [
        ItemORM(owner_id=finder, item_type="found", title=m.target, category=m.category,
                campus_zone=m.found_zone, color=m.color, event_time=BASE_TIME + timedelta(hours=m.hours),
                public_summary=f"拾到{m.target}")
        for m in MATCHES
    ]
    db.add_all([*lost, *reversed(found)])
    db.flush()
    labels = tuple((query.id, target.id) for query, target in zip(lost, found, strict=True))
    db.commit()
    return labels


def test_matching_benchmark(db, client, users, headers):
    assert len({m.target for m in MATCHES}) == len(MATCHES) >= 20
    labels = _inventory(db, users)
    hits = 0
    for query, target in labels:
        result = _data(client.get(f"{API}/match/{query}?top_k=5", headers=headers))
        candidates = result["candidates"]
        if candidates and candidates[0]["found_item"]["id"] == target:
            hits += 1
    accuracy = hits / len(labels)
    print(f"Top-1 Match Accuracy = {accuracy:.2%} ({hits}/{len(labels)})")
    assert accuracy >= 0.85


def _claim_pair(db, finder, number, case, zone):
    # Fresh identity for every trial, so risk never depends on prior rejections.
    seeker = UserORM(student_no=f"202612{number:04d}", username=f"认领人{number}",
                     email=f"claim{number}@example.org", password_hash="disabled")
    db.add(seeker)
    db.flush()
    seeker_id = seeker.id
    common = dict(title=case.title, category=case.category, estimated_value=case.value,
                  public_summary=case.title, campus_zone=zone)
    features = [
        {"feature_key": "mark", "prompt_hint": "辨识标记", "expected_answer": case.mark},
        {"feature_key": "detail", "prompt_hint": "其他细节", "expected_answer": case.detail},
    ]
    lost = ItemORM(owner_id=seeker_id, item_type="lost", event_time=BASE_TIME, **common)
    found = ItemORM(owner_id=finder, item_type="found", event_time=BASE_TIME + timedelta(hours=2),
                    private_features_json=json.dumps(features, ensure_ascii=False), **common)
    db.add_all([lost, found])
    db.flush()
    pair = {"lost_item_id": lost.id, "found_item_id": found.id}
    db.commit()
    return seeker_id, pair


class Outcome(NamedTuple):
    decision: str
    rounds: int
    milliseconds: float


def _measure(client, headers, pair, answers, preferences):
    started = perf_counter()
    session = _data(client.post(f"{API}/start", headers=headers, json=pair), 201)
    payload = {
        "answers": [
            {"challenge_id": question["id"], "answer": answer}
            for question, answer in zip(session["challenges"], answers, strict=True)
        ],
        "seeker_preferences": preferences,
    }
    response = client.post(f"{API}/{session['id']}/respond", headers=headers, json=payload)
    elapsed = (perf_counter() - started) * 1000
    result = _data(response)
    decision = result["arbiter_decision"]
    assert result["state"] == {
        "AUTO_APPROVE": "APPROVED",
        "REJECT_SUSPICIOUS": "REJECTED",
        "REQUIRE_MORE_EVIDENCE": "NEED_EVIDENCE",
        "ESCALATE_ADMIN": "ESCALATED",
    }[decision]
    assert 0 <= result["round_count"] <= 4
    if decision == "AUTO_APPROVE":
        assert result["handover_plan"] and result["round_count"] > 0
    return Outcome(decision, result["round_count"], elapsed)


def _evaluate(cases, db, client, finder, settings):
    zones = ("gym", "canteen_2", "dorm_north", "teaching_building_b", "lab_center")
    slots = ("次日 12:30-13:00", "次日 18:00-18:30")
    for index, case in enumerate(cases):
        zone = zones[index % len(zones)]
        preferences = {
            "preferred_zones": [zone, "library"] if index % 2 else ["library", zone],
            "preferred_slots": [slots[index % 2]],
            "urgency": 0.7,
        }
        seeker, pair = _claim_pair(db, finder, index, case, zone)
        headers = bearer(seeker, settings)
        yield _measure(client, headers, pair, (case.stated_mark, case.stated_detail), preferences)


def test_claim_benchmark(db, client, users, settings):
    assert _data(client.get("/api/v1/health"))["llm_mode"] == "offline_heuristic"
    assert db.get_bind().dialect.name == "sqlite"
    assert min(len(LEGITIMATE), len(IMPOSTORS)) >= 20
    assert all(case.value < 500 for case in LEGITIMATE)
    assert len({case.title for case in LEGITIMATE + IMPOSTORS}) == len(LEGITIMATE + IMPOSTORS)

    sessions = tuple(_evaluate(LEGITIMATE + IMPOSTORS, db, client, users[1], settings))
    owners, impostors = sessions[:len(LEGITIMATE)], sessions[len(LEGITIMATE):]
    approvals = sum(result.decision == "AUTO_APPROVE" for result in owners)
    decisions = Counter(result.decision for result in impostors)
    direct = decisions["REJECT_SUSPICIOUS"]
    blocked = direct + decisions["REQUIRE_MORE_EVIDENCE"] + decisions["ESCALATE_ADMIN"]
    approval = approvals / len(owners)
    rejection = blocked / len(impostors)
    latency = median(result.milliseconds for result in sessions)
    rounds = mean(result.rounds for result in sessions)
    print(f"Legitimate Claim Approval Rate = {approval:.2%} ({approvals}/{len(owners)})")
    print(f"Impostor Rejection Rate = {rejection:.2%} ({blocked}/{len(impostors)})")
    print(f"Direct REJECT_SUSPICIOUS Rate = {direct / len(impostors):.2%} ({direct}/{len(impostors)})")
    print(f"Impostor decisions = {dict(decisions)}")
    print(f"Median Offline Latency = {latency:.3f} ms (start + respond, n={len(sessions)})")
    print(f"Avg Bargain Rounds = {rounds:.3f} (n={len(sessions)})")
    assert approval >= 0.85
    assert rejection >= 0.90
    assert latency < 100
    assert rounds <= 4
