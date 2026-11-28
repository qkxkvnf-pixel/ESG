# -*- coding: utf-8 -*-
# 베스트샵 32개 지점 반경 5km 주변 영업처 자동 갱신 (매주 실행용)
# 미술학원 / 유치원·어린이집 / 입시학원 / 웨딩업체 / 인테리어업체 / 관공서 를 새로 모아서
# 같은 폴더에 index.html 을 다시 만듭니다. (전화번호 없는 업체는 제외)
# 1~2시간 걸립니다. 실패하면 기존 index.html 은 그대로 남습니다.

import requests, json, math, time, os, sys, datetime
from concurrent.futures import ThreadPoolExecutor

# GitHub 에서 돌릴 때는 Secrets 에 저장한 KAKAO_KEY 를 자동으로 씁니다. (내 PC에서 돌릴 때만 아래에 직접 붙여넣으세요)
KAKAO_KEY = os.environ.get("KAKAO_KEY") or "여기에_카카오_REST_API_키"
# ▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲

HEAD = {"Authorization": "KakaoAK " + KAKAO_KEY}
BASE = "https://dapi.kakao.com/v2/local/search/"
RADIUS_M = 5000
OUTPUT = os.environ.get("OUTPUT", "index.html")

BRANCHES = [
    ("일산본점", "경기 고양시 일산동구 중앙로 1312"),
    ("운정본점", "경기 파주시 미래로 319"),
    ("덕양본점", "경기 고양시 덕양구 화중로 48"),
    ("삼송본점", "경기 고양시 덕양구 고양대로 1982"),
    ("대화점", "경기 고양시 일산서구 중앙로 1547"),
    ("백석점", "경기 고양시 일산동구 중앙로 1074"),
    ("스타필드 운정점", "경기 파주시 와석순환로515번길 70"),
    ("이케아 고양점", "경기 고양시 덕양구 권율대로 420"),
    ("부평구청점", "인천 부평구 길주로 520"),
    ("중동본점", "경기 부천시 원미구 길주로 285"),
    ("계양본점", "인천 계양구 계양대로 52"),
    ("검단본점", "인천 서구 원당대로 847"),
    ("풍무점", "경기 김포시 김포대로 733"),
    ("김포구래점", "경기 김포시 김포한강4로 507"),
    ("오정점", "경기 부천시 소사로 693"),
    ("강화점", "인천 강화군 강화읍 강화대로 284"),
    ("인천본점", "인천 미추홀구 인주대로 482"),
    ("송도본점", "인천 연수구 하모니로178번길 22"),
    ("남동구청점", "인천 남동구 소래로 668"),
    ("청라점", "인천 서구 국제대로 237"),
    ("미추홀점", "인천 미추홀구 독배로 255"),
    ("간석점", "인천 부평구 경원대로 1009"),
    ("연수점", "인천 연수구 먼우금로 208"),
    ("가좌석남점", "인천 서구 가정로 185"),
    ("평촌본점", "경기 안양시 동안구 흥안대로 427"),
    ("의왕점", "경기 의왕시 경수대로391번길 1"),
    ("은계점", "경기 시흥시 은행고길 2"),
    ("비산점", "경기 안양시 동안구 관악대로 236"),
    ("산본점", "경기 군포시 산본천로 56"),
    ("시화점", "경기 시흥시 정왕대로 230"),
    ("안양점", "경기 안양시 만안구 안양로 242"),
    ("시흥아울렛점", "경기 시흥시 서해안로 699"),
]

ART_WORDS = ("미술", "아트", "화실", "그림")
EXAM_WORDS = ("입시", "재수", "수능", "논술", "대입")
WEDDING_WORDS = ("웨딩", "예식", "스드메", "결혼", "드레스", "예물", "예복")
INTERIOR_WORDS = ("인테리어", "리모델링", "홈스타일링")
NOT_INTERIOR = ("가구", "침구", "커튼", "블라인드", "소품", "조명", "카페")
NOT_KIDS = ("애견", "반려", "강아지", "도그", "펫", "멍그린", "놀러오개")

KINDS = ["미술학원", "유치원·어린이집", "입시학원", "웨딩업체", "인테리어업체", "관공서"]


def get(path, params):
    for _ in range(3):
        try:
            r = requests.get(BASE + path, headers=HEAD, params=params, timeout=10)
        except requests.RequestException:
            time.sleep(1)
            continue
        if r.status_code == 200:
            return r.json()
        if r.status_code in (401, 403):
            print("\n[오류] 카카오 키가 거절되었습니다. 키와 '카카오맵 사용 설정'을 확인하세요.")
            print(r.text)
            sys.exit(1)
        time.sleep(1)
    return None


def geocode(addr):
    d = get("address.json", {"query": addr}) or {}
    if not d.get("documents"):
        d = get("keyword.json", {"query": addr}) or {}
    if d.get("documents"):
        return float(d["documents"][0]["y"]), float(d["documents"][0]["x"])
    return None


def dist_m(lat1, lng1, lat2, lng2):
    p = math.pi / 180
    a = (math.sin((lat2 - lat1) * p / 2) ** 2
         + math.cos(lat1 * p) * math.cos(lat2 * p) * math.sin((lng2 - lng1) * p / 2) ** 2)
    return 12742000 * math.asin(math.sqrt(a))


def one_point(args):
    path, extra, clat, clng, radius_m = args
    found = {}
    for page in range(1, 4):
        d = get(path, dict(extra, x=clng, y=clat, radius=radius_m, page=page, size=15))
        if not d:
            break
        for it in d["documents"]:
            found[it["id"]] = it
        if d["meta"]["is_end"]:
            break
    return found


def search(ex, path, extra, lat, lng, step_km, radius_m):
    """카카오는 한 번에 45개까지만 주기 때문에, 5km 안을 작은 원 여러 개로 나눠서 검색합니다."""
    jobs = []
    n = int(6.5 / step_km) + 1
    for dy in range(-n, n + 1):
        for dx in range(-n, n + 1):
            ox, oy = dx * step_km, dy * step_km
            if math.hypot(ox, oy) > 5 + step_km * 0.71:
                continue
            clat = lat + oy / 111.0
            clng = lng + ox / (111.0 * math.cos(math.radians(lat)))
            jobs.append((path, extra, clat, clng, radius_m))
    found = {}
    for res in ex.map(one_point, jobs):
        found.update(res)
    return found


def keep(kind, it):
    name = it["place_name"]
    cat = it.get("category_name", "")
    if kind == "미술학원":
        return any(w in name for w in ART_WORDS)
    if kind == "유치원·어린이집":
        return (("유치원" in name or "어린이집" in name or "어린이집" in cat)
                and not any(w in name for w in NOT_KIDS))
    if kind == "입시학원":
        return "입시" in cat or any(w in name for w in EXAM_WORDS)
    if kind == "웨딩업체":
        return "결혼" in cat or "웨딩" in cat or any(w in name for w in WEDDING_WORDS)
    if kind == "인테리어업체":
        return any(w in name for w in INTERIOR_WORDS) and not any(w in name for w in NOT_INTERIOR)
    return True


def collect(ex, lat, lng):
    raw = {k: {} for k in KINDS}
    kw = "keyword.json"
    for q in ("미술학원", "미술교습소"):
        raw["미술학원"].update(search(ex, kw, {"query": q}, lat, lng, 2.0, 2000))
    raw["유치원·어린이집"].update(search(ex, kw, {"query": "유치원"}, lat, lng, 2.0, 2000))
    raw["유치원·어린이집"].update(search(ex, kw, {"query": "어린이집"}, lat, lng, 1.5, 1500))
    for q in ("입시학원", "재수학원"):
        raw["입시학원"].update(search(ex, kw, {"query": q}, lat, lng, 2.0, 2000))
    for q in ("웨딩", "예식장", "스드메"):
        raw["웨딩업체"].update(search(ex, kw, {"query": q}, lat, lng, 2.0, 2000))
    raw["인테리어업체"].update(search(ex, kw, {"query": "인테리어"}, lat, lng, 1.5, 1500))
    raw["인테리어업체"].update(search(ex, kw, {"query": "리모델링"}, lat, lng, 2.0, 2000))
    raw["관공서"].update(search(ex, "category.json", {"category_group_code": "PO3"}, lat, lng, 2.0, 2000))

    out = []
    for kind in KINDS:
        rows = []
        for it in raw[kind].values():
            if not it.get("phone") or not keep(kind, it):    # 전화번호 없는 업체 제외
                continue
            d = dist_m(lat, lng, float(it["y"]), float(it["x"]))
            if d > RADIUS_M:
                continue
            rows.append([it["place_name"],
                         it.get("road_address_name") or it.get("address_name", ""),
                         round(d / 1000, 1), it["phone"], it["id"]])
        rows.sort(key=lambda r: r[2])
        out.append(rows)
    return out


TEMPLATE = r'''<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>베스트샵 지점별 주변 영업처</title>
<style>
:root{--bg:#f6f6f8;--card:#fff;--tx:#1a1a1f;--sub:#6b6b76;--line:#e3e3e8;--acc:#a50034;--c0:#e8f1ff;--c1:#fff1e0;--c2:#e6f6ec;--c3:#f1eaff;--c4:#fde8f0;--c5:#eee;
box-sizing:border-box;padding-top:env(safe-area-inset-top,0px);padding-bottom:env(safe-area-inset-bottom,0px)}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#121215;--card:#1c1c21;--tx:#f0f0f3;--sub:#9a9aa6;--line:#2c2c33;--acc:#ff6b94;--c0:#1d2a40;--c1:#40301d;--c2:#1d3626;--c3:#2f2442;--c4:#40202d;--c5:#2a2a30}}
:root[data-theme="dark"]{--bg:#121215;--card:#1c1c21;--tx:#f0f0f3;--sub:#9a9aa6;--line:#2c2c33;--acc:#ff6b94;--c0:#1d2a40;--c1:#40301d;--c2:#1d3626;--c3:#2f2442;--c4:#40202d;--c5:#2a2a30}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--tx);font-family:-apple-system,"Apple SD Gothic Neo","Noto Sans KR","Malgun Gothic",sans-serif;padding:16px;max-width:900px;margin-inline:auto}
h1{font-size:20px;margin:4px 0 2px}
.note{font-size:12px;color:var(--sub);margin:0 0 12px}
.sum{display:grid;grid-template-columns:repeat(3,1fr);gap:6px;margin-bottom:12px}
.sum div{border-radius:10px;padding:8px 4px;text-align:center;font-size:11px;color:var(--sub)}
.sum b{display:block;font-size:17px;color:var(--tx)}
input{width:100%;padding:10px 12px;border:1px solid var(--line);border-radius:10px;background:var(--card);color:var(--tx);font-size:15px;margin-bottom:12px}
.grid{display:grid;grid-template-columns:repeat(2,1fr);gap:8px}
@media(min-width:600px){.grid{grid-template-columns:repeat(4,1fr)}}
.b{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:10px;text-align:left;color:var(--tx);font:inherit;cursor:pointer}
.b.on{border-color:var(--acc);box-shadow:0 0 0 1px var(--acc)}
.b h3{font-size:14px;margin:0 0 6px}
.ch{display:flex;gap:4px;flex-wrap:wrap}
.ch span{font-size:11px;border-radius:6px;padding:2px 6px}
.k0{background:var(--c0)}.k1{background:var(--c1)}.k2{background:var(--c2)}.k3{background:var(--c3)}.k4{background:var(--c4)}.k5{background:var(--c5)}
#detail{margin-top:14px;background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px}
#detail h2{font-size:16px;margin:0 0 2px}
.tabs{display:flex;gap:6px;overflow-x:auto;margin:8px 0}
.tabs button{border:1px solid var(--line);background:var(--bg);color:var(--tx);border-radius:16px;padding:6px 12px;font-size:13px;white-space:nowrap}
.tabs button.on{background:var(--acc);color:#fff;border-color:var(--acc)}
.row{display:flex;justify-content:space-between;gap:10px;padding:9px 0;border-top:1px solid var(--line);font-size:14px}
.row small{display:block;color:var(--sub);font-size:12px;margin-top:2px}
.row a{color:var(--acc);text-decoration:none}
.d{white-space:nowrap;color:var(--sub);font-size:12px}
</style>
</head>
<body>
<h1>베스트샵 지점별 주변 영업처</h1>
<p class="note">전화번호가 있는 업체만 · 카카오맵 기준 · 지점 반경 5km · 거리순 · 수집일 __DATE__</p>
<div class="sum" id="sum"></div>
<input id="q" placeholder="지점 검색" oninput="draw()">
<div class="grid" id="grid"></div>
<div id="detail" hidden></div>
<script>
var CATS=["미술학원","유치원·어린이집","입시학원","웨딩업체","인테리어업체","관공서"];
var SHORT=["미술","유치원","입시","웨딩","인테리어","관공서"];
var B=__DATA__;
var sel=-1,tab=0;
function esc(s){return String(s).replace(/[&<>"]/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]})}
function draw(){
var q=document.getElementById("q").value.trim(),t=[0,0,0,0,0,0],h="";
B.forEach(function(b,i){b.i.forEach(function(l,k){t[k]+=l.length});
if(q&&b.n.indexOf(q)<0)return;
h+='<button class="b'+(i==sel?" on":"")+'" onclick="pick('+i+')"><h3>'+esc(b.n)+'</h3><div class="ch">'+b.i.map(function(l,k){return '<span class="k'+k+'">'+SHORT[k]+" "+l.length+"</span>"}).join("")+"</div></button>"});
document.getElementById("grid").innerHTML=h||"검색 결과가 없습니다";
document.getElementById("sum").innerHTML=t.map(function(v,k){return '<div class="k'+k+'"><b>'+v.toLocaleString()+"</b>"+CATS[k]+"</div>"}).join("");
}
function pick(i){sel=i;tab=0;draw();show();document.getElementById("detail").scrollIntoView({behavior:"smooth"})}
function setTab(k){tab=k;show()}
function show(){
var d=document.getElementById("detail"),b=B[sel];d.hidden=false;
var rows=b.i[tab].map(function(r){
var tel=r[3]?' · <a href="tel:'+esc(r[3])+'">'+esc(r[3])+"</a>":"";
var map=r[4]?' · <a href="https://place.map.kakao.com/'+esc(r[4])+'" target="_blank" rel="noopener">지도</a>':"";
return '<div class="row"><div>'+esc(r[0])+"<small>"+esc(r[1])+tel+map+'</small></div><div class="d">'+r[2]+"km</div></div>"}).join("");
d.innerHTML="<h2>"+esc(b.n)+"</h2><p class='note'>"+esc(b.a)+"</p><div class='tabs'>"+CATS.map(function(c,k){return '<button class="'+(k==tab?"on":"")+'" onclick="setTab('+k+')">'+c+" "+b.i[k].length+"</button>"}).join("")+"</div>"+(rows||"결과가 없습니다");
}
draw();
</script>
</body>
</html>
'''


def main():
    if "여기에" in KAKAO_KEY:
        print("먼저 파일 위쪽 KAKAO_KEY 자리에 카카오 REST API 키를 붙여넣으세요.")
        sys.exit(1)
    start = time.time()
    result = []
    with ThreadPoolExecutor(4) as ex:
        for i, (name, addr) in enumerate(BRANCHES, 1):
            print("[%d/%d] %s 수집 중..." % (i, len(BRANCHES), name))
            pos = geocode(addr)
            if not pos:
                print("   주소를 찾지 못해 건너뜁니다:", addr)
                continue
            rows = collect(ex, *pos)
            result.append({"n": name, "a": addr, "i": rows})
            print("   " + " / ".join("%s %d" % (k, len(r)) for k, r in zip(KINDS, rows)))
    if len(result) < len(BRANCHES):
        print("\n일부 지점을 수집하지 못해서 index.html 을 바꾸지 않았습니다. 다시 실행해 주세요.")
        sys.exit(1)
    js = json.dumps(result, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html = TEMPLATE.replace("__DATA__", js).replace("__DATE__", str(datetime.date.today()))
    os.makedirs(os.path.dirname(OUTPUT) or ".", exist_ok=True)
    with open(OUTPUT + ".tmp", "w", encoding="utf-8") as f:
        f.write(html)
    os.replace(OUTPUT + ".tmp", OUTPUT)
    print("\n완료! %s 이(가) 새로 만들어졌습니다. (%d분 걸림)" % (OUTPUT, (time.time() - start) // 60))


if __name__ == "__main__":
    main()
