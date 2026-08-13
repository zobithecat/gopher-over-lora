# Gopher-over-LoRa와 기존 재난통신 체계 비교·평가 보고서

**작성일:** 2026-08-13  
**평가 대상:** `zobithecat/gopher-over-lora` main (`5f964b33c917d78368271c697ebbcf2c3a838707`) 및 저장소에 병합된 현행 LoRa 메시 프로토콜 문서  
**목적:** 이 설계가 재난통신 체계에서 맡을 수 있는 역할과 한계를 규명하고, 실증 가능한 재난정보 보조망으로 발전시키기 위한 우선순위를 제안한다.

> 이 문서는 기술 비교·설계 검토 자료다. 전파법상 적합성, KC 적합인증, 재난안전통신망 연동 승인을 대신하지 않는다.

---

## 1. 결론 요약

Gopher-over-LoRa는 **PS-LTE, P25/TETRA 같은 임무중요 음성망의 대체재가 아니다.** 현재 설계가 가장 잘하는 일은 다음과 같다.

1. 인터넷과 이동통신망이 끊긴 좁은 지역에 짧은 경보·제목·지시문을 저전력으로 뿌린다.
2. 원문을 Edge Router에 캐시하고, 단말은 개정번호와 헤드라인만 받아 필요한 문서만 요청한다.
3. 고정 기지국 없이 소수의 휴대형 릴레이를 배치해 2-hop 정도의 로컬 커버리지를 만든다.
4. 단말이 작고 저렴하며, 수신 위주로 운용하면 장시간 버틸 수 있다.

반대로 현재 상태에서 재난 핵심망으로 부르기 어려운 이유는 명확하다.

- 음성 PTT, 긴급통화, 우선·선점, 지령대, 가입자 관리가 없다.
- 현행 무선 프레임은 발신자 인증과 무결성 보호가 없고 PHY CRC도 꺼져 있다.
- 모든 릴레이가 같은 메시지를 다시 뿌리는 controlled flood라 노드·트래픽이 늘면 급격히 포화된다.
- 전달 보장, 종단 ACK, 선택 재전송, 다중 경로 품질 평가가 아직 불완전하다.
- CAP, PS-LTE MCData, P25/TETRA, 셀 브로드캐스트 등 외부 재난 표준과 직접 상호운용되지 않는다.
- 현행 `922.0 MHz / +22 dBm` 설정은 KR920 공식 지역 파라미터와 차이가 있어 국내 적법성·인증 확인이 선행돼야 한다.
- 저장소 안에서도 두 wire format이 충돌한다. Python 레퍼런스는 `GA|...`/`GH|...`와 SHA-256 기반 ID를 쓰지만, 실제 운용 정본은 `!GA<TAB>...`/`!GH<TAB>...`와 CRC32-base36 ID를 쓴다.

따라서 권장 포지션은 다음 한 문장으로 정리된다.

> **“공식 지휘·음성망이 아니라, 공식 경보 원문을 저대역폭 로컬 메시로 전달하고 저장하는 독립형 최후단(last-mile) 재난정보 보조망.”**

가장 현실적인 체계는 경쟁이 아니라 계층화다.

```text
CAP/기관 원문 ─┬─ PS-LTE·LTE/5G·셀브로드캐스트: 주 경로
               ├─ 위성/HF: 광역 백업·현장 백홀
               └─ Gopher Edge cache
                       ↓
                  LoRa 경보/목차 flood
                       ↓
              저전력 단말·건물 내부·대피소
```

---

## 2. 평가 대상의 정확한 정의

### 2.1 현행 운용 LoRa 프로토콜

저장소의 `lora/PROTOCOL.md`가 설명하는 실제 운용망은 다음과 같다.

| 계층 | 현행 방식 |
|---|---|
| PHY | 922.0 MHz, LoRa SF9, BW 125 kHz, CR 4/6, sync word 0x12, +22 dBm, PHY CRC off |
| 외피 | `R\|src\|pktid\|ttl\|payload` |
| 전달 | TTL 3 controlled flood, `(src,pktid)` 48개 ring dedup, 릴레이 CAD/LBT |
| 노드 | T-Deck, pager, 고정 릴레이 2대, RPi Edge Router, 기타 제어 노드 |
| 응용 | 채팅, heartbeat, ping/pong, 뉴스 목차·본문 요청, 팬 제어 |
| 뉴스 | `!GA`, `!GH`, `!GL`, `!GQ`, `!GD` |
| 재난 확장 | `!AL` 경보, `!SR` 상황보고가 예약됐으나 미구현 |

`!GA`/`!GH`는 개정판 전체 목차를 broadcast하고, 사용자가 기사를 열 때만 `!GQ`/`!GD`로 본문을 요청한다. 이 구조는 **“헤더는 push, 본문은 pull”**이라는 저대역폭 설계 원칙을 잘 따른다.

### 2.2 새 Python 레퍼런스

`src/gopher_lora/`는 다음을 구현한다.

- Mac의 agopher → RPi Edge signed webhook
- Gopher 원문 재조회와 SHA-256 revision 검증
- SQLite 이벤트·radio outbox
- `GA`/`GH` 60-byte 프레임 생성
- HMAC-SHA256, timestamp, idempotency

Python 3.13 환경에서 현재 11개 단위시험은 모두 통과한다. 그러나 SX1262/DX-LR02 송신 어댑터와 문서 전송 상태기계는 아직 없다.

### 2.3 반드시 해결할 두 설계의 충돌

| 항목 | Python 레퍼런스 | 실제 LoRa 정본 |
|---|---|---|
| 구분자 | `|` | TAB |
| type | `GA`, `GH` | `!GA`, `!GH` |
| revision | SHA-256 앞 8 hex | raw menu CRC32 base36 |
| article ID | selector SHA-256 앞 24 bit, hex | selector CRC32 base36 |
| GH 메타 | category, importance, time delta 포함 | 제목 중심의 더 짧은 live frame |

이는 단순 문서 차이가 아니라 **무선 상호운용 실패**다. 재난 기능을 더하기 전에 하나의 versioned wire specification과 golden test vector를 정본으로 만들어야 한다.

---

## 3. 재난통신에 필요한 평가 기준

재난통신은 평상시 메시징과 목표함수가 다르다. 본 보고서는 다음 기준을 사용한다.

1. **생존성:** 인터넷, 기지국, 전력, 백홀이 끊겨도 동작하는가.
2. **즉시성:** 긴급 호출·경보가 수 초 안에 도착하고 우선 처리되는가.
3. **확장성:** 다수 단말과 동시 트래픽에서 망이 버티는가.
4. **도달성과 침투성:** 실외·실내·지하·산악에서 어느 정도 커버하는가.
5. **신뢰성:** 오류검출, ACK, 재전송, 중복제거, store-and-forward가 있는가.
6. **보안·신뢰:** 누가 보냈는지, 변조됐는지, 취소 명령이 진짜인지 알 수 있는가.
7. **상호운용성:** 다른 기관·제조사·경보망과 연결되는가.
8. **전력·휴대성:** 장시간 정전에서 운용 가능한가.
9. **운영성:** 지령, 그룹, 키, 펌웨어, 자산, 로그를 관리할 수 있는가.
10. **법·표준 적합성:** 주파수·출력·인증·기관 사용 요건을 충족하는가.

---

## 4. 주요 체계별 상세 비교

### 4.1 한국 재난안전통신망(PS-LTE) / 3GPP MCX

한국 재난안전통신망은 경찰·소방·지자체 등이 공동 사용하는 전국 단일 PS-LTE 망이다. 행정안전부 2025 가이드에 따르면 3GPP Release 13 기반이며, 718–728 MHz uplink와 773–783 MHz downlink에 각각 10 MHz 면허대역을 사용한다. MCPTT, eMBMS, QoS·우선순위, 가입자 인증, 지령 기능을 제공하며 ProSe는 off-network 단말 간 직접통신을 위한 구성요소다. 향후 Release 14 계열 MCData·MCVideo 확장도 제시돼 있다.

**PS-LTE가 우세한 부분**

- 음성 그룹통화, 비상통화, 우선·선점, 빠른 호 연결
- 면허대역, 전국망, 기관 가입자·단말 인증
- 높은 데이터율, 영상·지도·위치·파일
- 지령대, 통화그룹, 녹취, 운영센터, 표준 시험
- 다기관 공조와 공식 법적·운영적 권한

**Gopher-over-LoRa가 보완할 수 있는 부분**

- 기지국 전파가 약한 실내·지하·붕괴지역의 매우 작은 데이터
- 휴대형 릴레이를 현장에 즉석 배치
- 수신 위주 초저전력 단말
- 공식망과 상용망이 동시에 닿지 않는 최후단
- Edge에 캐시된 문서의 로컬 재배포

**판정:** PS-LTE는 지휘·통제의 주망이고 Gopher-over-LoRa는 독립된 최후단 데이터 보조망이다. LoRa를 PS-LTE 대체물로 설계하면 음성, 인증, 운영, 법제에서 실패한다. 반대로 PS-LTE/CAP에서 받은 공식 메시지를 LoRa용 축약 manifest로 변환하는 gateway로 설계하면 역할이 선명해진다.

### 4.2 P25·TETRA·DMR 계열 LMR

P25와 TETRA는 공공안전용 land mobile radio의 대표 체계다. 핵심은 사람의 즉각적인 음성 PTT, 그룹 호출, emergency alarm/call, 직접통신(DMO 또는 simplex), 중계기 기반 광역 운용이다. CISA는 P25를 제조사 간 상호운용을 위한 표준군으로 설명하며, 별도의 공인 시험 프로그램(P25 CAP)까지 운영한다.

**LMR의 강점**

- 장갑을 끼고도 가능한 즉시 PTT와 명확한 현장 절차
- 인프라 없이 단말 간 direct mode 가능
- rugged 단말, 고출력, 교체형 배터리, 차량·휴대·기지 장비 생태계
- 긴급버튼, 우선통화, 동적 그룹, 지령 연계
- 표준 기반 다제조사 상호운용과 적합성 시험
- 일부 체계의 강한 음성·링크 암호화

**LMR의 약점**

- 데이터율과 긴 문서 전송은 제한적
- 인프라와 전문 단말 비용이 높다.
- 대중 수신기나 초소형 정보 단말로 확장하기 어렵다.
- 아날로그·디지털·밴드·키·기관별 설정이 다르면 현장 상호운용이 깨질 수 있다.

**Gopher-over-LoRa와의 관계:** 음성 전술망은 LMR가 압도적으로 적합하다. 반면 LoRa는 “말을 계속 듣지 않아도 남아 있는 짧은 문자 경보·지도 참조·대피소 공지”에 유리하다. 둘은 경쟁보다 음성/데이터 이중화 관계다.

### 4.3 상용 LTE/5G, 셀 브로드캐스트, CAP 기반 대국민 경보

상용망과 셀 브로드캐스트는 이미 보급된 스마트폰 수백만 대에 지역 경보를 동시에 전달할 수 있다. CAP(Common Alerting Protocol)은 전달 무선기술 자체가 아니라, 여러 경보망이 공유하는 all-hazard 경보 데이터 모델이다. CAP 1.2는 sender, identifier, msgType(Alert/Update/Cancel), scope, category, urgency, severity, certainty, effective/onset/expires, area, instruction, 관련 메시지 참조와 서명 호환성을 정의한다.

**기존 대국민 경보의 강점**

- 별도 단말 배포 없이 막대한 수신자 규모
- 지리적 타기팅, 다국어, 동일 경보의 여러 매체 동시 배포
- broadcast 특성상 수신자 수 증가가 개별 SMS처럼 선형 부하를 만들지 않는다.
- 기관의 공식 경보 발령·취소 절차와 결합

**약점**

- 기지국, 코어망, 백홀, 단말 배터리에 의존
- 로컬 정전·기지국 손상·산악 음영에서 도달하지 않을 수 있다.
- 대개 단방향이며 현장 상황보고에는 별도 채널이 필요하다.
- 긴 문서와 지속적인 오프라인 탐색에는 한계가 있다.

**가장 중요한 설계 시사점:** Gopher-over-LoRa는 CAP 전체 XML을 무선으로 보낼 필요가 없다. Edge에서 CAP를 검증·저장하고, 무선에는 `CAP-lite manifest + content hash + 짧은 instruction`만 보내면 된다. 단말이 본문을 열 때 캐시된 원문을 분할 전송한다.

### 4.4 LoRaWAN

LoRaWAN은 battery-operated IoT를 위한 표준 LPWA 네트워크다. 일반적으로 end device → gateway → network server → application server의 star-of-stars 구조이며, 양방향 통신, end-to-end 보안, device class, ADR, multicast, roaming 등을 표준화한다.

**LoRaWAN이 우세한 부분**

- 공개 표준과 대규모 상용 생태계
- join, frame counter, network/application key, 무결성·암호화
- 다중 gateway 수신과 network server dedup
- ADR와 여러 채널을 이용한 주파수·airtime 효율
- 인증·관리 도구와 클라우드/사설망 선택지

**Gopher-over-LoRa가 우세한 부분**

- gateway/server가 없어도 노드 간 flood 가능
- 완전 로컬 mesh와 peer-to-peer 실험이 단순
- 재난 문서라는 응용 모델을 직접 최적화할 수 있다.
- 고정된 소규모 망에서는 구축이 싸고 빠르다.

**주의점:** LoRa PHY를 쓴다고 LoRaWAN의 보안·상호운용·규제 적합성이 따라오는 것은 아니다. 현재 Gopher-over-LoRa는 LoRaWAN이 아니라 proprietary raw-LoRa MAC이다.

### 4.5 Meshtastic

Meshtastic은 가장 가까운 비교 대상이다. 공식 문서상 패킷 ID dedup, hop limit, 재전송, ACK 요청, 암호화된 application payload, PHY payload CRC, 최대 약 200-byte 응용 payload, 채널 키, priority와 일부 next-hop 정보를 제공한다.

| 항목 | Gopher-over-LoRa | Meshtastic |
|---|---|---|
| 주목적 | revisioned news/document·재난정보 실험 | 범용 off-grid text/location/telemetry |
| mesh | TTL 3 controlled flood | managed flooding + 역할/일부 next-hop |
| payload | 60-byte UTF-8 line 중심 | protobuf 기반 약 200-byte app payload |
| 암호 | 무선 payload 없음 | channel PSK로 app payload 암호화 |
| 오류검출 | 현행 PHY CRC off | payload CRC 사용 |
| ACK/재전송 | 부분적·응용별 미완성 | ACK 요청과 최대 재전송 지원 |
| 문서 모델 | revision, headline, fetch-on-open | 기본 제공 아님, 모듈 개발 필요 |
| 생태계 | 자체 펌웨어·소수 노드 | 다수 보드·앱·커뮤니티·운용 경험 |

**판정:** 무선 mesh 기반을 새로 만드는 목적이 아니라면 Meshtastic 위에 Gopher/CAP 모듈을 얹는 방안도 반드시 비교 실험해야 한다. 독자 MAC을 유지할 이유는 60-byte 극단 최적화, 기존 DX-LR02 호환, 특정 UI·연구 목적에서 찾아야 한다. 그렇지 않으면 검증된 ACK·CRC·키·보드 생태계를 다시 만드는 비용이 크다.

### 4.6 APRS와 아마추어 패킷 무선

APRS는 위치·객체·날씨·bulletin·message·alert를 공유하는 아마추어 무선 데이터 채널이다. 넓은 커뮤니티와 digipeater/iGate 경험, 간결한 broadcast 데이터, 지도 기반 상황인식은 재난 현장에서 유용하다.

**장점:** 기존 아마추어 인력·장비, 위치/상황 표준, 장거리 VHF 및 일부 위성·인터넷 gateway.  
**한계:** 아마추어 자격과 업무통신 규제, 공개 채널, 낮은 데이터율, 혼잡, 기관 인증·기밀성 한계.

Gopher-over-LoRa는 면허 불요 ISM 기반 일반 단말을 목표로 할 수 있고 응용을 자유롭게 설계할 수 있다. APRS는 더 오래 검증된 운용 문화와 광역 인프라가 있다. 재난기관의 정식 명령망이라기보다 양쪽 모두 보조 정보망 성격이 강하다.

### 4.7 Winlink/HF·VHF radio email

Winlink는 인터넷이 없는 곳에서도 아마추어·정부 무선 경로로 email, attachment, 위치, 날씨, bulletin을 전달하며 smart radio relay로 완전 오프라인 운용도 가능하다.

**Winlink가 우세한 부분**

- HF를 이용한 수십~수천 km 백홀
- store-and-forward email과 비교적 풍부한 메시지
- 국제적인 비상통신 운용 경험

**Gopher-over-LoRa가 우세한 부분**

- 값싸고 작은 자동 수신기
- 로컬 broadcast와 즉시 표시
- 안테나·튜닝·자격을 포함한 전문 운용 부담이 작다.

**권장 결합:** HF/위성이 현장 Edge에 CAP·문서를 들여오고 LoRa가 대피소·건물·인근 단말로 재배포하는 구조가 좋다.

### 4.8 위성 메신저·위성전화

Iridium/inReach류는 현지 기지국이 무너져도 하늘이 보이면 광역 양방향 메시지와 SOS를 제공한다.

**강점:** 지역 인프라와 무관한 광역 백홀, 이동 중 사용, 구조기관 연결.  
**약점:** 실내·지하·도심 협곡과 안테나 가림, 단말·가입비, 사업자·위성망 의존, 다수 주민에게 로컬 broadcast하는 용도에는 비효율적.

LoRa와 위성은 매우 상보적이다. 위성 단말 1대로 공식 정보를 Edge에 받고, 수십~수백 개의 값싼 LoRa 수신기에 나눠주는 방식이 경제적이다.

### 4.9 DTN Bundle Protocol과 AODV

IETF Bundle Protocol v7은 간헐 연결, 큰·가변 지연, 높은 오류율 환경에서 store-carry-forward overlay를 제공한다. BPSec은 bundle의 integrity와 confidentiality를 표준화한다. AODV는 필요할 때 RREQ/RREP로 loop-free unicast route를 찾고 링크 단절에 대응한다.

Gopher-over-LoRa의 `revision + cache + fetch-on-open`은 이미 DTN과 비슷한 사고방식을 일부 갖는다. 하지만 현재 각 릴레이는 지속 저장하지 않고 즉시 flood하므로 진정한 store-carry-forward는 아니다. 또한 문서의 “AAODV” 표현은 표준 AODV와 자체 변형을 구분해 정의할 필요가 있다.

**권고:** 60-byte 무선 프레임에 BPv7 전체 헤더를 직접 넣는 것은 과하다. 대신 다음 원칙만 차용한다.

- 메시지 lifetime/expiry
- custody 또는 durable queue
- content hash와 immutable object
- 접촉이 생기면 요약 inventory 교환
- 우선순위와 hop limit
- 전달 실패 이유·재시도 한도

고정 릴레이가 2~5개뿐이면 초기에는 AODV보다 정적 parent/gradient routing이 더 단순하고 예측 가능하다. 이동 노드와 경로가 늘어난 뒤 AODV를 검토하는 편이 낫다.

---

## 5. 종합 비교표

점수는 1(매우 약함)~5(매우 강함)의 상대 평가다. 실제 배치·주파수·출력·지형에 따라 달라진다.

| 체계 | 인프라 단절 생존 | 즉시 음성 | 짧은 경보 | 긴 데이터 | 저전력 | 대규모 수신 | 인증·보안 | 표준 상호운용 | 배치비용 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Gopher-over-LoRa 현행 | 4 | 1 | 4 | 2 | 5 | 2 | 1 | 1 | 5 |
| 한국 PS-LTE/MCX | 3 | 5 | 5 | 5 | 2 | 4 | 5 | 5 | 1 |
| P25/TETRA/DMR | 4 | 5 | 3 | 1~2 | 3 | 3 | 4 | 4 | 2 |
| 상용망+셀브로드캐스트 | 2 | 4 | 5 | 5 | 3 | 5 | 4 | 5 | 5(기존망 활용) |
| LoRaWAN 사설망 | 3 | 1 | 3 | 2 | 5 | 4 | 4 | 5 | 4 |
| Meshtastic | 4 | 1 | 3 | 2 | 4 | 2~3 | 3 | 3 | 5 |
| APRS | 4 | 1 | 3 | 1~2 | 3 | 3 | 1~2 | 4(아마추어 내) | 3 |
| Winlink/HF | 5 | 1 | 3 | 3 | 2 | 2 | 2~3 | 4 | 2~3 |
| 위성 메신저 | 5(하늘 노출) | 1~3 | 4 | 2~3 | 3 | 1~2 | 4 | 4 | 2 |
| 방송 라디오 | 3 | 1 | 5 | 1 | 5(수신) | 5 | 3 | 5 | 4 |

비용 점수는 **5가 저렴하고 쉬움**을 뜻한다. Gopher-over-LoRa의 보안 점수는 미래 계획이 아니라 현재 on-air 구현을 평가한 것이다.

---

## 6. Gopher-over-LoRa의 핵심 강점

### 6.1 데이터 형식이 재난 정보의 비대칭성과 잘 맞는다

재난 현장에서는 중앙·현장 거점이 많은 사람에게 공지하고, 개인 단말은 드물게 짧은 상태만 올리는 경우가 많다. 현행 문서가 가정하는 “구조화된 downlink + tiny rare uplink”는 합리적이다.

### 6.2 revision 기반 동기화가 late join과 중복 전송에 강하다

단말은 개정번호를 보고 오래된 목차를 버리고 새 목차를 구성한다. 같은 헤드라인은 idempotent overwrite할 수 있다. 메시지 순서가 일부 섞여도 최종 상태를 복원하기 쉽다.

### 6.3 Edge cache가 중앙망과 무선망을 분리한다

LoRa 단말이 IP·DNS·TLS·Gopher client를 모두 가질 필요가 없다. RPi만 upstream에 접속하고 무선에는 작고 안정적인 객체 ID와 제목을 보낸다. 인터넷이 나중에 끊겨도 캐시된 문서를 계속 제공할 수 있다.

### 6.4 push header / pull body는 airtime을 아낀다

문서 전체를 모든 단말에 반복 전송하지 않고, 제목만 broadcast한 뒤 실제로 여는 문서만 보낸다. 정보량이 많고 관심이 분산되는 상황에 유리하다.

### 6.5 소규모·사전배치 망은 매우 싸게 만들 수 있다

범용 MCU·LoRa 모듈·RPi·보조배터리로 구성 가능하고 통신사 가입이 필요 없다. 몇 개 건물·대피소·산악 코스처럼 경계가 명확한 현장에서 실증하기 좋다.

---

## 7. 치명적 약점과 위험

### 7.1 현행 무선 경보에는 권위가 없다

`src`는 3글자 평문이며 암호학적 신원과 연결되지 않는다. 공격자는 같은 PHY 설정으로 `!AL`, `!GA`, 팬 제어 등을 위조할 수 있다. 문서의 미래 Ed25519 “인증 배지” 구상은 방향은 좋지만 아직 구현되지 않았다.

특히 “서명되지 않은 경보도 표시한다”는 철학은 가용성 측면의 이유가 있지만, 다음 UI·정책 구분이 없으면 spoof가 실제 경보와 같은 권위를 얻는다.

- 기관 서명 확인: **공식**
- 사전 등록 현장키: **현장 확인**
- 서명 없음: **미확인 제보**
- 서명 실패·폐기 키: **위험/차단**

미확인 메시지를 보이는 것과 공식 대피명령처럼 처리하는 것은 다른 문제다. 자동 actuator 명령은 반드시 인증된 발신자만 허용해야 한다.

### 7.2 PHY CRC off는 재난 데이터에 부적절하다

충돌·잡음으로 변형된 프레임 중 형식이 망가진 것은 drop되지만, 우연히 parse 가능한 변조는 통과할 수 있다. 제목 한 글자 오류보다 `expires`, 지역, 대피 방향, 명령 값 오류가 훨씬 위험하다.

최소 요구는 다음과 같다.

- PHY payload CRC on
- 응용 frame CRC16 또는 object chunk CRC
- 완성 문서 CRC32/SHA-256
- 인증 메시지는 signature 검증까지 완료한 뒤 공식 표시

### 7.3 flood 확장성이 낮다

60-byte frame의 단일 ToA가 문서 추정 약 0.43초라면, 원 송신 1회와 두 릴레이 재송신은 약 1.29 radio-seconds를 쓴다. 헤드라인 7개와 announce 1개만 해도 약 10.3 radio-seconds다. 여기에 1.5초 pacing, 충돌 회피, 재방송, 다른 traffic이 더해진다.

노드 수가 늘면 다음 현상이 생긴다.

- 같은 패킷을 여러 릴레이가 중복 송신
- hidden node 때문에 CAD만으로 피하지 못하는 충돌
- 경보·본문·heartbeat·채팅·제어가 한 채널에서 경쟁
- 48-entry dedup ring 밖으로 밀린 과거 패킷이 다시 돌 가능성
- 많은 단말의 `!GL`/`!GQ` 동시 요청으로 request implosion

현재 방식은 수십 노드의 희소 traffic 실증에는 맞지만, 군중 수백~수천 명의 공용망 모델에는 맞지 않는다.

### 7.4 전달 보장과 완전성 판단이 약하다

`!GA` count로 목차 완성 여부는 판단할 수 있으나, 빠진 `!GH`를 bitmap으로 선택 요청하는 기능은 없다. `!GD`도 missing chunk selective NAK보다 전체 재요청에 가깝다. 단방향 링크에서는 요청 자체가 Edge로 올라가지 않을 수 있다.

### 7.5 단일 채널·고정 PHY·flag-day 변경

모든 노드가 같은 frequency/SF/BW를 써야 하며 PHY를 바꾸면 전체 reflash/reconfiguration이 필요하다. 혼잡·간섭 시 자동 channel migration, beaconed PHY profile, fallback channel이 없다.

### 7.6 LLM 원문 가공 위험

agopher가 LLM으로 사건을 묶고 요약하는 것은 평시 뉴스에는 유용하지만, 생명안전 명령에서는 hallucination·숫자·지명·부정문 변형이 치명적이다.

재난 모드에서는 다음 원칙이 필요하다.

- LLM은 공식 경보의 발령·취소·대피 방향을 생성하지 않는다.
- 원문 서명과 hash를 보존한다.
- 제목 축약도 규칙 기반 우선, LLM 사용 시 사람 승인 또는 원문 병기
- `Update`와 `Cancel` 관계를 CAP identifier/reference로 기계 처리
- 요약 실패 시 원문 앞부분을 안전하게 truncate하는 fallback

### 7.7 전파 적합성 위험

LoRa Alliance KR920-923 RP002-1.0.3은 LPWA IoT 중심주파수를 920.9~923.3 MHz로 제시하고, end device 최대 EIRP를 920.9~921.9 MHz에서 10 dBm, 922.1~923.3 MHz에서 14 dBm, gateway를 23 dBm으로 표기한다. 또한 KR920 LoRaWAN은 국내 규정 준수를 위해 LBT를 사용한다.

현행 문서의 `922.0 MHz / +22 dBm`은 이 표의 end-device profile과 일치하지 않는다. raw-LoRa 장치의 정확한 분류와 허용치는 LoRaWAN 문서만으로 확정할 수 없지만, 다음은 분명하다.

- 922.0 MHz가 허용된 중심주파수·대역폭 마스크에 맞는지 확인
- +22 dBm conducted power가 아니라 안테나 이득 포함 EIRP로 검토
- gateway와 end-device 분류가 실제 제품에 적용되는지 확인
- LBT threshold, 관측시간, 최대 송신시간, 휴지시간을 국내 최신 고시로 검증
- 모듈 인증이 최종 안테나·출력·펌웨어 조합까지 포괄하는지 확인

이 검증 전에는 실외·고출력·상시 운용을 확대하지 않는 것이 안전하다.

---

## 8. 재난 시나리오별 적합성

### 시나리오 A: 건물 붕괴, 외부에 Edge와 휴대 릴레이 배치

**적합도: 높음(조건부)**

- 외부 Edge가 공식 정보를 수신해 건물 주변으로 짧은 경보를 반복 broadcast
- 저전력 pager가 구조·대피 정보를 표시
- uplink가 약해도 downlink-only 경보는 전달 가능

필수 조건은 소형 안테나의 실제 penetration test, 인증된 경보, 반복 cadence, 배터리 시간, relay 위치 훈련이다.

### 시나리오 B: 대피소 여러 곳에 공지·배급·날씨 정보 배포

**적합도: 높음**

revisioned menu와 cache가 잘 맞는다. 음성 방송과 종이 게시판을 보완할 수 있다. 단말이 고정이고 relay topology를 미리 설계할 수 있어 flood의 약점도 줄어든다.

### 시나리오 C: 산불·홍수 현장의 기관 지휘통신

**적합도: 낮음(보조정보만 중간)**

기관 지휘에는 PS-LTE/LMR의 PTT, priority, 녹취, 지령, 인증이 필요하다. LoRa는 대피소 상태·센서·짧은 공지를 보조할 수 있지만 지휘망이 될 수 없다.

### 시나리오 D: 도시 전체 통신망 마비, 시민 수천 명에게 배포

**적합도: 낮음**

사전 배포된 단말·릴레이가 없으면 즉시 사용할 수 없다. 단일 채널 flood는 밀집 규모를 감당하기 어렵다. FM/AM 방송, 위성 백홀, 이동 기지국, 셀 브로드캐스트 복구가 우선이다.

### 시나리오 E: 산악·도서 지역의 장기 고립

**적합도: 중간**

로컬 배포에는 좋지만 광역 정보를 Edge로 가져오는 위성/HF 백홀이 필요하다. line-of-sight와 고지 relay 배치가 성능을 좌우한다.

### 시나리오 F: 악의적 방해·가짜 대피명령

**적합도: 현재 매우 낮음**

spread spectrum은 강한 jammer나 같은 LoRa PHY의 protocol-aware 공격을 막지 못한다. 서명, key rotation, replay protection, multi-channel fallback, operator verification가 필요하다.

---

## 9. 권장 목표 아키텍처

### 9.1 역할 분리

```text
[공식 입력 계층]
 CAP / PS-LTE API / 기관 승인문 / 위성·HF 수신
                    │
                    ▼
[Trust Gateway]
 서명 검증 → 발령·갱신·취소 관계 검사 → immutable 원문 저장
                    │
                    ▼
[Gopher/DTN Edge]
 revision manifest + content-addressed cache + durable outbox
                    │
                    ▼
[LoRa Alert Plane]
 짧은 인증 manifest, 우선순위 flood, 반복·만료
                    │
                    ▼
[LoRa Document Plane]
 요청 기반 chunk, static/gradient unicast, selective repair
```

경보 plane과 문서 plane을 논리적으로 분리해야 한다. 경보는 작고 반복적이며 preemptive이고, 본문은 느리고 중단·재개 가능해야 한다.

### 9.2 CAP-lite 필드 제안

무선 manifest에는 적어도 다음 의미가 있어야 한다.

| 필드 | 목적 |
|---|---|
| protocol/version | 이전 단말의 안전한 무시 |
| alert_id, issuer_key_id | 메시지와 발신기관 식별 |
| msg_type | Alert / Update / Cancel / Ack / Error |
| references | 어떤 경보를 갱신·취소하는지 |
| urgency/severity/certainty | 우선순위와 UI 강도 |
| area_code | 대상 지역 필터 |
| effective/expires | 오래된 경보 자동 폐기 |
| content_hash | Edge 원문과 무선 본문 일치 확인 |
| instruction_short | 즉시 읽는 최소 행동 지시 |
| signature_ref | 분할 signature object 연결 |

XML을 직접 보내지 말고 compact CBOR 또는 엄격한 binary/text hybrid로 인코딩한다. Edge는 원래 CAP 원문을 그대로 보존한다.

### 9.3 신뢰 정책

Ed25519 detached signature는 64 bytes라 현재 60-byte inner frame 하나에 들어가지 않는다. 따라서 다음 중 하나가 필요하다.

1. manifest hash를 서명한 signature object를 2~3 frame으로 분할
2. 경보 본문은 content-addressed object로 두고 signature를 한 번만 전달·cache
3. 사전 배포된 기관별 공개키와 짧은 key ID 사용

권장 수신 정책은 다음과 같다.

- signed official update/cancel: 정상 적용
- unsigned alert: “미확인 정보” inbox에 표시, 공식 상태를 덮어쓰지 못함
- unsigned cancel/all-clear: signed alert를 절대 해제하지 못함
- invalid signature/replay/expired: 격리 또는 차단
- actuator/system control: authorization allowlist 통과 시에만 실행

### 9.4 무선 신뢰성과 혼잡 제어

- PHY CRC를 켠다.
- relay는 수신 즉시 모두 전송하지 말고 rank 기반 jitter와 duplicate suppression을 쓴다.
- alert, routing, request, document, telemetry의 priority queue를 분리한다.
- `!AL` 도착 시 document stream을 pause/resume한다.
- full menu 대신 missing `art_id` 또는 bitmap repair를 지원한다.
- document chunk는 CRC16, 전체 object는 SHA-256으로 확인한다.
- fixed site 초기판은 static/gradient tree로 unicast하고, mobility 필요 시 AODV를 실험한다.
- durable relay queue와 expiry를 넣어 짧은 단절을 store-and-forward로 넘긴다.
- request에는 deterministic node slot + random jitter + Edge coalescing을 모두 적용한다.
- 주파수·PHY fallback profile을 미리 서명된 configuration으로 배포한다.

---

## 10. 구현 우선순위

### P0 — 실외 실증 전 필수

1. **wire format 단일화:** live `!GA/!GH`와 Python `GA/GH` 충돌 제거, protocol version 추가
2. **전파 적합성 확인:** 주파수, EIRP, LBT, KC 범위 검증 후 설정 수정
3. **PHY CRC on 및 golden RF test:** DX-LR02/SX1262 전 노드 호환 확인
4. **공식/미확인 UI 분리:** unsigned가 official state를 덮지 못하도록 구현
5. **경보 최소 schema:** alert ID, issuer, update/cancel, area, severity, expiry, hash
6. **Ed25519 manifest 서명:** key ID, replay 방지, 폐기 목록, signature fragmentation
7. **자동 제어 인증:** `!FAN`, 향후 actuator는 unsigned 명령 거부
8. **LLM 안전경계:** 공식 원문·취소는 생성 금지, hash와 원문 보존

### P1 — 소규모 재난 실증 수준

1. selective NAK와 missing headline repair
2. alert preemption과 traffic class scheduler
3. relay rank/jitter, request coalescing, flood storm test
4. Edge/relay durable store-and-forward와 expiry
5. 부팅 후 cache summary sync
6. 배터리·전원·watchdog·SD corruption 복구
7. CAP ingest/verify gateway
8. 현장 배치·relay placement SOP와 QR quick-start

### P2 — 확장·상호운용

1. static/gradient unicast와 AODV 비교 실험
2. 다중 채널·rate adaptation·fallback profile
3. PS-LTE/MCData 또는 기관 API 연동 가능성 협의
4. 위성/HF/상용망 multi-backhaul
5. 제조사 독립 시험 vector와 conformance harness
6. 장애·보안·사용성 훈련 및 외부 red-team

---

## 11. 검증 시험 계획과 합격 기준 제안

### 11.1 RF·전달 시험

| 시험 | 권장 측정값 |
|---|---|
| 단일 hop/2 hop/3 hop | P50/P95 전달지연, packet delivery ratio |
| 실내·지하·계단·붕괴 모사 | 위치별 RSSI/SNR/PDR heatmap |
| hidden node | 동시 송신 수에 따른 collision·복구율 |
| 10/30/100 node 부하 | alert P95 지연, airtime, queue depth, drop rate |
| 경보 중 본문 전송 | alert preemption 시간과 본문 재개 성공률 |
| relay·Edge 재부팅 | 중복·유실·pktid 충돌·queue 복구 |
| 단방향 링크 | downlink 경보 성공, uplink 실패 표시 |

초기 실증 목표 예시는 다음과 같다.

- 3-hop 이내 공식 경보 P95 도달 10초 이하
- 계획된 커버리지에서 3회 반복 후 경보 수신율 99% 이상
- 서명 오류·replay·expired 경보 공식 UI 적용 0건
- relay/Edge 전원 재인가 후 durable queue 자동 복구
- 30-node 동시 menu request에서도 alert traffic starvation 없음

이는 법정·공공안전 인증 수치가 아니라 프로젝트 내부 gate다.

### 11.2 보안 시험

- `src` spoof, pktid replay, revision rollback
- signed alert 뒤 unsigned cancel/all-clear
- 폐기된 key와 미래 timestamp
- signature fragment drop·교체·재조합 공격
- malformed UTF-8, delimiter injection, oversized count/chunk
- request flood와 storage exhaustion
- Gopher upstream DNS/host 변경, webhook replay, outbox duplication
- physical capture 후 key extraction·device cloning

### 11.3 운영·사람 시험

- “공식/현장확인/미확인” 아이콘을 3초 내 구별하는가
- Update와 Cancel이 원 경보와 연결되어 보이는가
- 청각·시각 장애, 야간, 장갑, 공황 상태에서 조작 가능한가
- 배터리 교체와 relay 배치를 비전문가가 문서만 보고 수행 가능한가
- 다국어 원문과 축약문이 모순되지 않는가

---

## 12. 최종 판정

### 기술성

아이디어의 핵심인 **revisioned manifest + Edge cache + fetch-on-open + 저전력 flood**는 재난정보 보조망에 적합하다. 뉴스 서비스를 재난 문서 전달의 리허설로 삼은 것도 좋은 실증 전략이다.

### 현재 성숙도

현 단계는 **연구용 프로토타입/소규모 field experiment**다. 코드 일부는 견고하지만, 실제 무선 정본과 Python 레퍼런스가 갈리고, radio adapter·신뢰 모델·규제 적합성·혼잡제어가 완성되지 않았다. 생명안전 경보를 공식적으로 의존할 수준은 아니다.

### 전략적 가치

가치는 “새 재난안전통신망”을 만드는 데 있지 않다. 다음 빈틈을 채우는 데 있다.

- 공식망이 닿지 않는 마지막 수백 m~수 km
- 대피소·건물·산악 구간의 저전력 문자 공지
- 위성/HF/PS-LTE로 들어온 공식 정보를 값싼 다수 단말로 재배포
- 통신 복구 전까지 Edge cache를 오프라인 정보서버로 유지

### 한 줄 권고

> **독자적인 지휘망을 목표로 키우기보다, CAP-compatible signed alert와 DTN cache를 가진 “LoRa 최후단 보조망”으로 좁혀야 성공 가능성이 높다.**

---

## 13. 주요 출처

모든 웹 자료는 2026-08-13 확인.

1. 프로젝트 저장소, [zobithecat/gopher-over-lora](https://github.com/zobithecat/gopher-over-lora), commit `5f964b33c917d78368271c697ebbcf2c3a838707`.
2. 행정안전부, [재난안전통신망 장비·서비스 도입·개발 가이드라인(2025.6)](https://www.mois.go.kr/cmm/fms/FileDown.do?atchFileId=FILE_00140475HY1X3Qp&fileSn=0).
3. 행정안전부, [Disaster and Safety Communications Network (Korea Safe-net)](https://www.mois.go.kr/eng/sub/a03/bestPractices7/screen.do).
4. 3GPP, [Mission Critical Services in 3GPP](https://www.3gpp.org/technologies/mc-services).
5. CISA, [Project 25 (P25)](https://www.cisa.gov/safecom/project-25).
6. U.S. DHS, [Project 25 Compliance Assessment Program](https://www.dhs.gov/science-and-technology/p25-cap).
7. ETSI, [Wireless and mobile technologies / Critical Communications](https://www.etsi.org/technologies/tetra).
8. LoRa Alliance, [What is LoRaWAN?](https://lora-alliance.org/about-lorawan/).
9. LoRa Alliance, [RP002-1.0.3 LoRaWAN Regional Parameters](https://lora-alliance.org/wp-content/uploads/2021/05/RP-2-1.0.3.pdf), KR920-923 §2.11.
10. Meshtastic, [How it works / packet structure](https://meshtastic.org/docs/overview/).
11. OASIS, [Common Alerting Protocol Version 1.2](https://docs.oasis-open.org/emergency/cap/v1.2/CAP-v1.2-os.html).
12. Winlink, [Winlink Global Radio Email](https://winlink.org/).
13. APRS, [Automatic Packet Reporting System](https://www.aprs.org/).
14. IETF, [RFC 9171: Bundle Protocol Version 7](https://www.rfc-editor.org/rfc/rfc9171.html).
15. IETF, [RFC 9172: Bundle Protocol Security](https://www.rfc-editor.org/rfc/rfc9172.html).
16. IETF, [RFC 3561: Ad hoc On-Demand Distance Vector Routing](https://www.rfc-editor.org/rfc/rfc3561.html).
17. FirstNet, [What is FirstNet?](https://www.firstnet.com/what-is-firstnet.html) — 전용 공공안전 broadband의 비교 사례.

