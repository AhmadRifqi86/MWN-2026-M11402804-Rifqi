# Final Project — EDCA Parameters Under Realistic Multimedia Traffic

**Student:** M11402804 · Ahmad Rifqi Fadhlurrahman · Advanced path (own topic: IEEE 802.11e EDCA, ns-3 Wi-Fi)

**Research question (A3 §3.3):** Is the EDCA parameter set that is best under saturation still the best when traffic is non-saturated, bursty or frame-based? If not, which set is best for each traffic model, and how much QoS does the saturation-tuned set lose?

**Modification, starting from the A4 baseline:**
1. **Traffic models:** four traffic classes per station (voice, XR video, web, background), each with variable packet lengths. The same network is driven by four arrival models (saturated, Poisson, MMPP, application models) and by two forms of time-varying load: the number of active users n(t) and the per-user rate λ(t).
2. **Parameter policy:** a policy search over the 12 EDCA knobs (CWmin, CWmax and AIFSN for each AC), run once per traffic model.
3. **Control-theoretic analysis and a closed-loop policy:**
   - the static gain of each knob;
   - the pole (settling time) of the queue and its frequency response;
   - a quasi-stationary (Hammerstein) prediction and the Jensen bias;
   - a gain-scheduled EDCA controller.

**Outcome:**

- **Answer: no.** The saturation-optimal EDCA set is the *worst* of five sets under realistic traffic. It supports two stations fewer than the 802.11e default under Poisson traffic and one fewer under application traffic, and is also the worst under MMPP.
- **What decides the answer:** the arrival process, not packet length. With the same mean load, the default's QoS capacity is 5 stations under MMPP and 8 under both Poisson and application traffic. Variable vs fixed packet length does not change it.
- **What the realistic optima do:** every one puts BE below BK (AIFSN 7–9) and widens VI's window, the opposite of the saturation optimum.
- **Control-theoretic analysis:**
  - knob gains change sign between regimes;
  - priority orders the poles: VO, VI and BE settle in tens of ms, BK in hundreds;
  - the time-of-day load is quasi-static;
  - MMPP's capacity loss is Jensen's gap of a convex load curve, predicted to within 2–3 points;
  - near capacity the network is bistable: a run can collapse and stay collapsed until the load drops.
- **Over a compressed day (100 runs per policy):** the static set with the most margin (Poisson-optimal) collapses in 12 of 100 runs, against 49 of 100 for the application-optimal set and every run for the default. A gain-scheduled controller adds nothing over its high-load set.
- **n(t) vs λ(t):** carrying the same peak load with 7 busier stations instead of 12 removes the default's collapse entirely (0 of 100 vs 100 of 100). The number of contenders, not the load alone, sets the stability margin.

---

## Contents

1. [Problem and motivation](#1-problem-and-motivation)
2. [Related work](#2-related-work)
3. [System model](#3-system-model)
4. [The modification](#4-the-modification)
5. [ns-3 setup](#5-ns-3-setup) (flowchart, how to repeat it)
6. [Results](#6-results): baseline bridge, traffic models, packet-length ablation, policy search, cross-evaluation
7. [Control-theoretic analysis](#7-control-theoretic-analysis): static gain, poles, Bode and quasi-static model, closed loop over a day, λ(t) vs n(t)
8. [Limitations](#8-limitations)
9. [Conclusion](#9-conclusion)
10. [References](#references)

---

## 1. Problem and motivation

Both A4 baselines answer *how should EDCA's parameters (CWmin, CWmax, AIFSN per AC) be set* under one assumption: **every queue is always full** (saturation). Kong et al. use it to derive the per-AC throughput and delay of a 3-D Markov chain; Xiao uses it to show how each knob trades one class against another. A4 reproduced both in ns-3.48 and confirmed the main lesson: AIFS differentiation is strong, and at high load it starves the lowest AC.

Real WLAN traffic is not saturated:
- **Voice** sends a 172-byte packet every 20 ms during talkspurts and almost nothing in silence.
- **XR video** sends a burst of 2–4 packets every 16.7 ms, and a frame that misses its 10 ms budget is useless.
- **Web** traffic is heavy-tailed: most objects are small, a few are huge.
- **The number of users** changes over the day (A1's load profile).

Under these loads, queues are mostly empty, and the quantities that decide QoS change:
- what matters is how *bursts* drain and how long a *frame* waits, not the throughput share of a full queue;
- a delay-tail percentile becomes the metric, not mean throughput.

So a parameter set tuned for saturation can be wrong exactly where it matters.

**Why it matters.** Access points ship with the 802.11e defaults, and the literature's "optimal" EDCA sets are saturation-optimal. If those sets lose QoS capacity under realistic traffic, then:
- operators are tuning against the wrong model;
- the question becomes when, and how fast, EDCA should adapt.

**What this project does:**
1. **Measure the problem.** It measures how many stations the default set supports with every QoS target met (QoS capacity), under four arrival models with the same mean rates.
2. **Search per traffic model.** It searches the 12-knob parameter space separately for each traffic model and cross-evaluates every resulting set under every model.
3. **Analyse the loop.** It treats the network as a plant (input: n(t), knobs; output: per-AC delay) and measures its gain, poles and frequency response. That says whether load changes are slow enough for a fixed or switched set, and it motivates a simple gain-scheduled controller, tested on a compressed day.

## 2. Related work

| Work | What it does | What this project takes from it, or adds |
|---|---|---|
| Bianchi, JSAC 2000 [3] | 2-D Markov chain for saturated DCF | The modelling template both baselines extend |
| **Kong et al., JSAC 2004 [1]** (baseline, A4 Part I) | 3-D Markov chain per AC: AIFS, virtual collisions, retry limit; saturated; validated with NS-2 | The network (one AP, stations carrying several ACs, uplink, ideal channel) and its lesson: the low AC pays, and AIFS can starve it |
| **Xiao, TWC 2005 [2]** (baseline, A4 Part II) | 2-D chain per class with W₀, σ and retry limit; saturated; frame loss | The knob-by-knob view of priority. Its Figs. 5–11 are static-gain curves under saturation |
| Banchs & Vollero, Computer Networks 2006 [6] | Closed-form optimal CWmin/CWmax under saturation (weighted max-min fairness); finds AIFS unused in the optimum | An example of a saturation-optimal configuration, the kind of set this project tests under realistic traffic |
| Malone, Duffy & Leith, ToN 2007 [7] | DCF model for non-saturated, heterogeneous stations | Shows that the saturation assumption changes the answer; here the non-saturated question is asked in ns-3 instead of with a model |
| Tinnirello & Bianchi, ToN 2010 [8] | Re-derives EDCA modelling around AIFS slot counting | Why AIFS needs care in any model; ns-3 implements the standard's counting directly |
| Boggia et al., ToN 2007 [9]; Patras et al., TMC 2011 [10] | Feedback control of 802.11e (HCCA scheduler) and of contention parameters (multivariable control) | Precedent for treating EDCA as a control loop. This project uses simpler tools (gain, pole, Bode, gain scheduling) to decide *when* adaptation is needed |
| Morse, Oper. Res. 1955 [11] | Relaxation time of a queue, growing as (1 − ρ)⁻² near saturation | The predicted pole of the queue (§7.2) |
| Brady 1969 [12]; Crovella & Bestavros 1997 [13]; 3GPP TR 38.838 [14] | Voice talkspurt model; heavy-tailed (Pareto) web traffic; XR video model (used in A2) | The application traffic models (§4.2) |

**The gap.** Kong et al., Xiao and Banchs & Vollero all derive or validate parameters under saturation. Adaptive schemes [9, 10] adapt, but do not say when a fixed saturation-tuned set is good enough. This project:
- measures how much a saturation-tuned set loses under realistic traffic;
- uses the loop's time constant to say when adaptation is worth it.

## 3. System model

### 3.1 Network (kept from the A4 baseline)

| | A4 baseline (Kong et al. in ns-3) | Final project |
|---|---|---|
| Topology | 1 AP + M stations on a 5 m circle, ideal channel, uplink | same |
| ACs per station | 2: AC3 → AC_VO, AC1 → AC_BK | **4: VO, VI, BE, BK**, one flow each |
| Traffic | saturated, 1000-byte frames | **4 arrival models plus n(t) and λ(t), variable packet lengths** (§4) |
| PHY | 802.11b, 11 Mb/s, RTS/CTS | **802.11a, 54 Mb/s data, 24 Mb/s control, basic access** |
| EDCA | Table I values for two ACs | **policy under test**; baseline = 802.11e defaults for OFDM PHYs |
| TXOP limit · retry limit | 0 (one frame per access) · 7 | same |
| Measurement | throughput, head-of-line → ACK delay | same, **plus** end-to-end MAC delay, tails, budget violations, frame-level XR deadlines, starvation |

**Why the PHY changes.** 802.11b at 11 Mb/s carries about 4–5 Mb/s of 1000-byte frames with RTS/CTS (A4: S ≈ 0.31). A station here offers ≈ 2.5 Mb/s (1.5 Mb/s of it XR video), so 802.11b would be in overload at two stations with any parameters, and there would be nothing for a policy to decide. The MAC is unchanged: EDCA, the AC mapping, the uplink star and the measurement code all carry over. With 802.11a's OFDM timing (slot 9 µs, SIFS 16 µs) the 802.11e defaults for VO and VI are CW 3–7 and 7–15. With 1500-byte frames there are no hidden nodes, so basic access replaces RTS/CTS.

### 3.2 Inputs, outputs, metrics

```
inputs                       system                                   outputs / metrics
──────                       ──────                                   ─────────────────
n or n(t) active stations ─┐ 1 AP + n STAs, 802.11a 54 Mb/s        ┌─ per AC: goodput, loss
traffic model             ─┤ each STA: VO, VI, BE, BK queues       ├─ mean, 95th, 99th-pct delay
per-class message sizes   ─┤ EDCA: CWmin, CWmax, AIFSN per AC      ├─ budget violations (late + lost)
EDCA policy θ (12 knobs)  ─┤ optional controller: busy EWMA →      ├─ VI frames on time (≤ 10 ms)
                           ┘   switch θ_low / θ_high               ├─ BK starvation (loss)
                                                                   └─ QoS capacity n*(θ, traffic)
```

**QoS targets** (the A3 metrics made concrete):

| AC | Target | Source |
|---|---|---|
| VO | 95th-percentile delay ≤ 20 ms and ≤ 1 % of packets late or lost | WLAN-hop share of the 150 ms one-way voice budget (ITU-T G.114) |
| VI | ≥ 99 % of video frames complete within 10 ms | XR packet delay budget (3GPP, used in A2) |
| BE | none (best effort); 95th-percentile delay reported | — |
| BK | ≥ 95 % of offered traffic delivered | "no starved AC" (A3, from Kong et al.'s AIFS result) |

**QoS capacity n\*(θ, traffic)** is the largest n for which every target is met, on the mean over seeds, at that n and at every smaller n. It is the headline number for comparing policies.

## 4. The modification

### 4.1 Four traffic classes with variable packet lengths

Every station runs one flow per AC. A flow emits **messages**; a message larger than 1400 bytes is split into 1400-byte packets plus a remainder, as in A2. So packet lengths vary both because message sizes vary and because of the split.

| AC | Application | Message size | Mean rate per station |
|---|---|---|---|
| VO (UP 6) | voice call, G.711 with silence suppression | 172 B (20 ms of speech + RTP) during talkspurts; 22 B comfort-noise SID frame every 160 ms in silence | 30 kb/s |
| VI (UP 5) | XR / cloud-gaming video, the 3GPP model from A2 | frame ~ truncated Gaussian, mean R/(8·60) = 3125 B, STD 10.5 %, range 50–150 % → 2–4 packets | 1.5 Mb/s |
| BE (UP 0) | web objects | truncated Pareto, α = 1.5, x_m = 4 kB, cap 200 kB (mean ≈ 10.3 kB) → 1–143 packets | 0.5 Mb/s |
| BK (UP 1) | rate-limited backup | uniform 200–1400 B, one packet | 0.5 Mb/s |

Per station that is ≈ 2.5 Mb/s in four very different shapes: small periodic packets, 60 fps bursts, heavy-tailed bursts and a smooth background.

### 4.2 Traffic models and time-varying load

The **same message sizes and mean rates** are used in every non-saturated model, so only the arrival process changes between them:

| Model | Arrival process | Role |
|---|---|---|
| **saturated** | every AC always has 5 packets queued (refilled on every ACK or drop) | the papers' assumption, used to find the saturation-optimal policy |
| **Poisson** | Poisson message arrivals | non-saturated, not bursty |
| **MMPP** | 2-state MMPP per flow: ON 0.1 s / OFF 0.3 s (exponential), OFF rate = 0.1 × ON rate, so ON = 3.08 × mean | bursty, still analysable (A1 / A3 discussion) |
| **application models** ("real") | VO: Brady talkspurts (ON 1.0 s / OFF 1.35 s, exponential) [12]; VI: periodic 60 fps with jitter, truncated Gaussian STD 2 ms, ±4 ms (A2); BE: Pareto ON/OFF periods (α = 1.4, mean ON 0.2 s / OFF 0.6 s), Poisson objects during ON [13]; BK: constant bit rate | the realistic case |
| **n(t)** | number of active stations varies over time (step, sine, compressed day); traffic per station = Poisson (step, sine) or application models (day) | time-of-day load as *more users* (A3 discussion) |
| **λ(t)** | n fixed, every station's rate scaled by r(t) (constant sweep or compressed day; details in §7.5) | time-of-day load as *busier users*, A1's original λ₁(t) |

**The application models per AC.** Poisson and MMPP apply one arrival rule to all four ACs. The application model instead gives each AC the arrival pattern of the application it carries:

![Application traffic per AC](assets/img/final/slides/app_traffic.png)

*One station's messages under `--traffic=real`, one row per AC; bar height = message size. The time spans differ: 6 s for VO, 12 s for BE, 0.25 s for VI and BK.*

| AC | Model | Arrival process | Message size | Mean rate | Source / deviation |
|---|---|---|---|---|---|
| VO | voice call, Brady talkspurts [12] | 2-state ON/OFF: talkspurt ~ Exp(mean 1.0 s), silence ~ Exp(mean 1.35 s), so 43 % of the time talking; one frame every 20 ms in a talkspurt, one SID frame every 160 ms in silence | 172 B (160 B G.711 + 12 B RTP) in talkspurts, 22 B SID in silence | ≈ 30 kb/s | **Spec:** G.711 at 64 kb/s, 20 ms frames [16]; RTP header 12 B; Brady's ON/OFF means [12]. **Deviation:** the 22 B SID every 160 ms is borrowed from AMR's comfort-noise update [17] (G.711 has no fixed SID interval); no IP/UDP header (28 B), because ns-3 packet sockets carry none, so a real VoIP frame would be 200 B. |
| VI | XR / cloud-gaming video, 3GPP model (A2) | periodic, 60 fps (16.7 ms), each frame shifted by an independent jitter ~ truncated Gaussian (STD 2 ms, \|J\| ≤ 4 ms) | frame ~ truncated Gaussian, mean 3125 B, STD 10.5 %, 50–150 % of the mean; split into 2–4 packets of ≤ 1400 B that enter the queue together | 1.5 Mb/s | **Spec:** frame rate, frame-size distribution (STD 10.5 %, 50–150 %) and jitter (STD 2 ms, ±4 ms) follow 3GPP TR 38.838 [14]. **Deviation:** the rate is scaled down from 3GPP's 30–60 Mb/s XR streams to 1.5 Mb/s, so that several stations fit on 802.11a; the 1400 B split is the A2 choice. |
| BE | web browsing, heavy-tailed ON/OFF [13] | browsing (ON) and reading (OFF) periods ~ Pareto, α = 1.4, means 0.2 s / 0.6 s (ON 25 % of the time); objects arrive as a Poisson process during ON, at 4× the mean object rate | object ~ truncated Pareto, α = 1.5, x_m = 4 kB, cap 200 kB (mean ≈ 10.3 kB); 1–143 packets | 0.5 Mb/s | **Literature, not a spec:** heavy-tailed ON/OFF with Pareto sizes and α ≈ 1–1.5 follow Crovella and Bestavros [13]. **Own choice:** the ON/OFF means, the 4–200 kB range and the rate, compressed so that bursts occur within a 20 s run. A standard HTTP model (3GPP) would use a lognormal main object, Pareto embedded objects and ≈ 30 s reading times. |
| BK | rate-limited backup | constant bit rate: one packet every 12.8 ms (= 800 B · 8 / 0.5 Mb/s) | uniform 200–1400 B, one packet | 0.5 Mb/s | **Own choice:** no standard defines a background-traffic model; CBR is the simplest smooth source. |

What the four shapes mean for the MAC:
- **VO** is light and periodic. Its talkspurts switch the station's voice load on and off at second time scales, far slower than the MAC's time constants (§7.2).
- **VI** is periodic but arrives in **bursts of 2–4 packets per frame**. When the frames of several stations overlap, those bursts collide, which is why the VI window matters so much (§6.4, finding 2). The jitter is small, so frames are more regular than Poisson frames, and VI meets its deadline at higher load under the application model than under Poisson (§6.2).
- **BE** is the burstiest class: Pareto ON periods with occasional very long sessions, and Pareto objects of up to 143 packets queued at once. These bursts are what delay VI frames, and every non-saturated optimum pushes BE behind BK (§6.4).
- **BK** is smooth and predictable, so it needs no priority to get its 0.5 Mb/s.

The A1 plan carried the time-of-day load as one arrival rate λ₁(t). In a WLAN the busy hour is mostly more users rather than faster users, since a call or a video stream has the same rate at any hour. So the main experiments use n(t), and λ(t) is run as well to test whether the difference matters (§7.5). Both are compared at the same aggregate load n·r.

### 4.3 Parameter policies compared

| Policy | How it is chosen |
|---|---|
| **802.11e default** (the baseline policy) | VO 3/7/2, VI 7/15/2, BE 15/1023/3, BK 15/1023/7 (CWmin/CWmax/AIFSN), ns-3's default for OFDM PHYs |
| **saturation-optimal** | search under saturation with the papers' view: maximize total throughput subject to head-of-line access-delay targets (VO 95th pct ≤ 20 ms, VI ≤ 10 ms) and BK ≥ 5 % of the throughput |
| **Poisson / MMPP / application-optimal** | the same search under each non-saturated model with the QoS targets of §3.2: J = −100 · Σ normalized violations + goodput [Mb/s] − 0.01 · BE 95th pct [ms] |
| **gain-scheduled controller** | closed loop: switches between two of the sets above from the measured channel load (§7.4) |

**Search.** Greedy coordinate ascent over the 12 knobs:
- **Grid:** CW ∈ {1, 3, 7, …, 1023} and AIFSN ∈ {2, …, 9}.
- **Step:** each iteration evaluates all one-step neighbours (19–24 policies) with the same 3 seeds (common random numbers), then moves to the best neighbour if it improves J by more than 0.05.
- **Design load:** the first n at which the default fails a target (10 stations for saturated, Poisson and application traffic; 6 for MMPP).
- **Runs:** 13 s each, with a 10 s statistics window.
- **Static gains:** the first iteration is also the static-gain map of §7.1.

### 4.4 Control-theoretic view

The network is treated as a plant:

```
          d(t): n(t), arrival bursts            (disturbance)
                    │
 θ (12 knobs) ──►  WLAN + queues  ──► y = per-AC delay / on-time / loss
       ▲                                   │
       └──── controller (§7.4) ◄── busy-fraction EWMA ◄┘
```

| Question | Tool | Experiment |
|---|---|---|
| Which knob moves which output, and in which direction? | static gain ∂J/∂θ at the default | first iteration of every search (§6.4, §7.1) |
| How fast does each AC react to a load change? | step response, 63 % time t₆₃ (one pole), against the queue's relaxation time | n: 4 → 6, 8, 9, 10 and back, 100 seeds (§7.2) |
| Which load variations does the network follow and which does it average? | frequency response (Bode) | sinusoidal n(t), 4 ↔ 9 stations, periods 0.05–5 s, 100 seeds (§7.3) |
| Can bursty performance be predicted from steady-state curves? | quasi-static (Hammerstein) model; Jensen's inequality | MMPP vs a mixture of Poisson curves (§7.3) |
| Does a switched policy help over a day? | gain scheduling on measured load | compressed day, 2 ↔ 12 stations over 120 s (§7.4) |
| Is the busy hour "more users" or "busier users"? | same load through n(t) or through λ(t) | rate sweep with n fixed; λ(t) day with 12 and 7 stations (§7.5) |

## 5. ns-3 setup

| Item | Setting |
|---|---|
| Simulator | ns-3.48 (commit d2add90b4), optimized build, in the `ns3lab` Docker image from A2 |
| Scenario | [`codes/final/mm-edca.cc`](codes/final/mm-edca.cc), one file, no ns-3 patch |
| Wi-Fi | `WifiHelper` with `WIFI_STANDARD_80211a`, `ConstantRateWifiManager` (OfdmRate54Mbps data, OfdmRate24Mbps control), EDCA set per AC with `QosTxop::SetMinCws / SetMaxCws / SetAifsns` on every station (and again by the controller at run time), TXOP limit 0, `FrameRetryLimit` 7, no RTS/CTS |
| Channel | `YansWifiChannel` default (log-distance), 5 m: no frame errors, no hidden nodes |
| Traffic sources | one `PacketSocket` per AC; the socket priority sets the UP (6, 5, 0, 1), which maps the frame to VO, VI, BE or BK; message generation and splitting in the scenario (§4.1–4.2); a byte tag carries station, AC, send time and message id |
| Queues | `WifiMacQueue` default size (500 packets). `MaxDelay` 500 ms for non-saturated traffic: a packet older than that is useless to every class and is counted as lost (queue drop); 3600 s for saturated runs, so no silent lifetime drops there (A4 §10) |
| Measurement | at the AP: per-packet delay from the socket send to reception at the AP; VI frame completion (last packet of the frame); loss = not received after a 0.6 s drain (retry drops + queue/lifetime drops); head-of-line → ACK access delay from the `Txop` traces; channel busy fraction from PHY state |
| Time | 3 s warm-up, then a 20 s statistics window (10 s in the search); step/sine/day runs log 2–500 ms bins |
| Seeds | `RngRun` = seed; 100 seeds (1–100) per point in every evaluation experiment, common to all policies (common random numbers); 3 common seeds in the search; error bars are 95 % intervals over seeds |
| Runs | ≈ 32,800 in total: load curves 5,200, ablation 5,200, search 1,695, cross-evaluation 13,500, steps 600, sines 700, n(t) day 700, rate sweep 4,400, λ(t) day 800 (configurations shared between experiments are simulated once and cached; ≈ 45 h on 18 parallel jobs) |

### Flowchart

![Flowchart](assets/img/final/fin_flowchart.png)

### How to repeat it

Everything, including the build, is one script (about 5–6 h with 16 parallel runs):

```bash
# host, from the repository root; container `ns3` from A2 (ns3lab image, ~/ns3-work mounted at /work)
bash codes/final/run_all.sh 16
```

It copies the scenario into `ns-3-dev/scratch`, builds it, then runs:

```bash
cd codes/final
python3 experiments.py loadcurve      # default policy, 4 traffic models, n = 2..14, 100 seeds
python3 experiments.py ablation       # fixed vs variable packet length
python3 search.py --traffic sat --n 10       # and poisson 10, mmpp 6, real 10
python3 experiments.py crosseval      # 5 policies × 4 traffic models
python3 experiments.py step           # control theory
python3 experiments.py sine
python3 experiments.py day            # compressed day n(t), open loop and controllers
python3 experiments.py ratecurve      # same load through the per-station rate, n = 12
python3 experiments.py rateday        # compressed day through lambda(t), 12 and 7 stations
python3 analysis.py all               # every figure in assets/img/final and every summary in results/
```

A single run, for example the application models at 9 stations with the default policy:

```bash
docker exec ns3 /work/final/bin/mm-edca --traffic=real --nSta=9 --seed=1 --simTime=23
```

Every run is cached by its arguments, so rerunning a step only simulates what is missing. The raw per-run results are in [`codes/final/results/`](codes/final/results/).

| File | Purpose |
|---|---|
| [`mm-edca.cc`](codes/final/mm-edca.cc) | the ns-3 scenario: 4 ACs, 4 arrival models, n(t) and λ(t), controller, all metrics |
| [`runner.py`](codes/final/runner.py) | parallel runner with a CSV cache |
| [`qos.py`](codes/final/qos.py) | QoS targets, objective J, policy grid, QoS capacity |
| [`search.py`](codes/final/search.py) | coordinate-ascent policy search |
| [`experiments.py`](codes/final/experiments.py) | every other experiment |
| [`analysis.py`](codes/final/analysis.py) | figures and summaries |
| [`run_all.sh`](codes/final/run_all.sh) | build and run everything |
| [`draw_flowchart.py`](codes/final/draw_flowchart.py) | the flowchart |
| [`results/`](codes/final/results/) | raw per-run results (one CSV per experiment), search paths and every summary table |

## 6. Results

### 6.1 Baseline reproduction (bridge from A4)

A4 reproduced Kong et al.'s Fig. 7 and Xiao's Figs. 2–5, 7, 9 in the same ns-3.48 build: the prioritization reproduces, the absolute values match once the PHY header and the retry limit are set as the papers assume, and ns-3 differentiates somewhat less than the analytical models (details in [A4](a4-M11402804-Ahmad%20Rifqi%20Fadhlurrahman.md)). The final project keeps A4's network and measurement code and changes three things at once: 4 ACs instead of 2, 802.11a instead of 802.11b (§3.1), and the traffic.

The saturated four-AC run below is the bridge: it is Kong's experiment with four ACs on the new PHY, and it must show Kong's lesson before anything else is changed.

![Saturated 4-AC network](assets/img/final/fin_saturation.png)

*Saturated, default 802.11e policy, 100 seeds × 20 s. (a) per-AC throughput; (b) head-of-line → ACK delay (BK dotted: it gets a handful of frames per run, so no interval is drawn).*

- **Kong's lesson holds.** The two high ACs take the channel. BK gets 3 kb/s at n = 2 and nothing measurable from n = 4 on; BE falls from 0.48 to 0.08 Mb/s. BK's access delay is seconds.
- **Total throughput collapses** from 14.4 Mb/s at n = 2 to 5.3 Mb/s at n = 10 and 3.1 Mb/s at n = 14. VO's CW of 3–7 and VI's 7–15 are tiny for 20–28 saturated high-priority queues, so most slots are collisions. This is the regime the saturation-optimal search (§6.3) fixes: it widens VO's window and makes VI more aggressive, but gives BK AIFSN 2.

### 6.2 The default policy under the three non-saturated traffic models

![Default policy, load curves](assets/img/final/fin_loadcurve.png)

*Default policy, n = 2…14, 100 seeds each; same mean rates (2.5 Mb/s per station) in every model. Dotted: QoS target; dashed: QoS capacity n\* of each model (MMPP 5, Poisson 8, application models 8).*

**QoS capacity of the default policy:**

| Traffic model | QoS capacity n\* | First target to fail (at n\* + 1) |
|---|---|---|
| Poisson | **8** | VI frames on time 0.966 < 0.99 |
| MMPP | **5** | VI frames on time 0.984 |
| application models | **8** | BK loss 0.054 > 0.05 (VI still 0.995) |

- **Same mean load, capacity 5 to 8.** The arrival process alone moves the QoS capacity by 3 stations (≈ 40 %). Mean channel load at the failure point is only 0.41 busy (MMPP, n = 6), against 0.67 for the others.
- **VI is the binding constraint under Poisson and MMPP; BK under application traffic.** VO's 95th percentile stays below 11 ms even at n = 14 (target 20 ms). The BK loss curve rises from 0 to 1 within three stations, so BK fails at most one or two stations after VI.
- **For video, the application models are *easier* than Poisson** (VI on time 0.995 vs 0.966 at n = 9, 0.978 vs 0.870 at n = 10), although they are "realistic". The video is periodic with small jitter, so its frames rarely meet each other's bursts. Poisson frames arrive at random and do. The capacity is the same (8) only because BK, which waits behind the video, loses 5.4 % at n = 9, just above its 5 % target.
- **Goodput peaks at 23–24 Mb/s at n ≈ 10 (busy ≈ 0.74) and then falls** to 15 Mb/s at n = 12: past capacity, BE's heavy-tailed objects fill the queues and the extra contention costs more than the extra demand brings.

### 6.3 Ablation: does variable packet length matter?

![Fixed vs variable packet length](assets/img/final/fin_ablation.png)

*Same models, every message of a class replaced by its mean length (VO 172 B, VI 3125 B, BE 10.3 kB, BK 800 B; split into 1400-byte packets in both cases).*

| | Poisson, variable | Poisson, fixed | application, variable | application, fixed |
|---|---|---|---|---|
| QoS capacity | 8 | 8 | 8 | 8 |
| VI frames on time, n = 10 | 0.870 | 0.888 | 0.978 | 0.983 |
| BE 95th pct, n = 9 | 130 ms | 139 ms | 177 ms | 188 ms |

**Length variability is a second-order effect** (no change in capacity, ≤ 2 points of on-time frames up to n = 10). The mean packet length is the same in both cases, because the split into 1400-byte packets dominates the length distribution of VI and BE. What matters is *when* traffic arrives (§6.2), not the exact size of each message. Past capacity, fixed lengths carry about 10 % more goodput (fewer short remainder packets per byte).

### 6.4 Policy search

![Search](assets/img/final/fin_search.png)

*(a) objective per iteration; (b) static gain of each one-step move at the default policy (normalized per model).*

| Traffic model (design n) | Optimal policy VO / VI / BE / BK (CWmin, CWmax, AIFSN) | J: default → optimum | Moves |
|---|---|---|---|
| saturated (10) | 7,15,2 / **1,7,2** / 31,1023,3 / **31,63,2** | −142 → 5.1 | 9 |
| Poisson (10) | 3,15,2 / **15,15,2** / 15,1023,**9** / 31,511,7 | −2166 → −111 (still infeasible) | 5 |
| MMPP (6) | 3,7,2 / 7,15,2 / 15,1023,**7** / 15,1023,7 | −174 → 14.9 | 1 (+ line search) |
| application (10) | 3,7,2 / **15,15,2** / 31,1023,**8** / 31,1023,**5** | −683 → 19.0 | 6 |

Three findings:

1. **Every non-saturated optimum starts with the same move: raise BE's AIFSN** (to 7, 8 or 9), i.e. put BE *below* BK. It is the largest positive static gain in all three non-saturated models. Under these loads BE's heavy-tailed bursts are what delays VI frames; BK is light and smooth (0.5 Mb/s CBR-like), so it can go first without hurting anyone. The 802.11e default ranks the ACs by label (BE above BK); the optimal order depends on how each class *behaves*.
2. **The same knob has opposite signs under saturation and under realistic traffic.** VI CWmax − (a smaller window for video) is the best move under saturation (+45) and among the worst under Poisson (−1438) and application traffic (−397). Under saturation, 10 VI queues are always contending and a short window shortens access time. Under frame traffic, the likely mechanism is that each frame puts 2–4 packets into the VI queue at once, and frames of different stations overlap in time: a short window then makes the overlapping bursts collide repeatedly, and each collision costs a frame its 10 ms. The non-saturated optima *widen* VI's window (CWmin 7 → 15).
3. **The saturation optimum is the opposite of the realistic ones on BK:** it gives BK AIFSN 2 and CWmax 63 (to buy the 5 % throughput share the saturated designer demands), whereas the realistic optima keep or only slightly raise BK's priority, because a non-saturated BK needs no help to get its 0.5 Mb/s.

The Poisson search ends infeasible: at 10 stations, Poisson VI frames cannot reach 99 % on time with any one-step-reachable set (VI frames on time improve from 0.87 to 0.977). Ten stations is above Poisson's capacity for every policy found (§6.5).

### 6.5 Cross-evaluation: every policy under every traffic model

Each of the five policies runs under every traffic model: n ∈ {4, 6, 7, 8, 9, 10, 11, 12} for the three non-saturated models and n ∈ {4, 8, 12} under saturation, 100 seeds × 20 s each (13,500 runs).

![Cross-evaluation](assets/img/final/fin_crosseval.png)

*Top: VI frames within 10 ms (target 0.99, dotted). Bottom: BE 95th-percentile delay, which is the price paid for it.*

**QoS capacity n\* (all targets met at every tested n up to n\*):**

| Policy | Poisson | MMPP | application | saturated: BK share ≥ 5 % and access-delay targets |
|---|---|---|---|---|
| 802.11e default | 8 | 4 † | 8 | never (BK share 0.0 %) |
| saturation-optimal | **6** (−2) | **4** (VI 0.92 at n = 6) | **7** (−1) | met at n = 4 and 8 (BK 5.1–5.8 %, 13.3 Mb/s at n = 4) |
| Poisson-optimal | **9** (+1) | **6** (+2 †) | **10** (+2) ‡ | never (BK 0.0 %) |
| MMPP-optimal | 8 | 6 | 9 | never |
| application-optimal | 8 | 6 | 10 | never (BK 0.1 %) |

† The cross-evaluation grid has no n = 5; the dense load curve (§6.2) gives the default an MMPP capacity of 5.
‡ At n = 11 it still delivers 0.995 of VI frames on time, but BK loses 17.1 %: the BK target is what stops it.

**What the table says:**

1. **The saturation-optimal set is the worst policy under every realistic model.** It loses two stations of QoS capacity against the *default* under Poisson traffic and one under application traffic. Under MMPP it passes at 4 stations (VI 0.995), but at 6 it delivers only 0.92 of VI frames on time, against 0.98–0.99 for every other set. Under its own model it is the only set that meets the targets. Each designer's set is best under its own assumption and the two assumptions disagree: **the answer to the research question is no.**
2. **Why it fails:** its VI window is 1–7, which under saturation shortens the access time, but under frame traffic makes overlapping video bursts collide (§6.4, finding 2); VI frames on time fall to 0.84 at n = 8 under Poisson and to 0.45 at n = 9 under application traffic. Its BK set (AIFSN 2, CWmax 63) gives BK priority it does not need. Its VO window (7–15, against 3–7) costs voice too: VO's 95th percentile passes 20 ms from n = 9 (MMPP 33 ms, Poisson 21 ms) and reaches 28–113 ms at n = 12. It is the only policy that ever breaks the voice target.
3. **The policy searched under the hardest non-saturated model generalizes best.** The Poisson-optimal set (searched where no set was feasible) is best or tied under all three non-saturated models and degrades most gracefully past capacity: at 12 stations of application traffic it still delivers 0.936 of VI frames on time, against 0.682 for the application-optimal set and 0.001 for the default. The MMPP-optimal set is the default with a single change (BE AIFSN 3 → 7) and already gains 2 stations under MMPP.
4. **The price is paid by BE.** Every non-saturated optimum puts BE last, and BE's 95th-percentile delay is 1.2–2.6× the default's between 6 and 9 stations (bottom row). BE has no target in A3; if it had one, this is where the trade-off would bind.
5. **Throughput is not the objective that matters.** At n = 10, total goodput differs by less than 1 Mb/s between the default and every non-saturated optimum (22.3–23.8 Mb/s across the three models); what changes is *who* gets the delay. The saturated designer's objective (total throughput) does not see that.

## 7. Control-theoretic analysis

### 7.1 Static gain: the sign of a knob depends on the traffic

The first search iteration (§6.4, Fig. (b)) is a finite-difference Jacobian ∂J/∂θ at the default policy: one ±1 grid step per knob, 3 common seeds.

- **Dominant knobs** are the AIFSNs of VI and BE and the VI window: VI AIFSN + is the single most harmful move under every model (−487 to −2505), BE AIFSN ± is the largest under every non-saturated model.
- **Sign reversals** between saturation and real traffic (VI CWmax, BK AIFSN) mean that a model linearized around the saturated operating point gives the wrong direction of control under realistic traffic. A controller designed with the papers' saturated models would push VI's window the wrong way.
- **Magnitude depends on the operating point:** at the MMPP design load (n = 6) the gains are 10× smaller than at n = 10. The plant is strongly nonlinear in n, so any linear analysis below is local (around one operating point) and gain scheduling on load is the natural structure.

### 7.2 Poles: step response in n(t)

At t = 8 s, after 5 s at 4 stations, n jumps to 6, 8, 9 or 10 (and back down from 8 or 10). Delays are averaged over 100 seeds in 5 ms bins; t₆₃ is the time to 63 % of the change (one pole: τ = t₆₃). The prediction is the relaxation time of a queue at the new load (Morse [11]), τ ≈ E[S]/(1 − √ρ)², with ρ the channel busy fraction and E[S] the mean channel time per packet.

![Step response](assets/img/final/fin_step.png)

| Step | ρ after | Morse τ | VO t₆₃ | VI t₆₃ | BE t₆₃ | BK t₆₃ | all packets t₆₃ |
|---|---|---|---|---|---|---|---|
| 4 → 6 | 0.40 | 1.6 ms | 15 ms | 10 ms | < 5 ms | 35 ms | < 5 ms |
| 4 → 8 | 0.57 | 3.7 ms | 10 ms | 10 ms | 35 ms | 50 ms | 40 ms |
| 4 → 9 | 0.67 | 7.4 ms | 25 ms | 40 ms | 25 ms | **260 ms** | 130 ms |
| 4 → 10 | 0.74 | 12.7 ms | 25 ms | 60 ms | 55 ms | **490 ms** | 325 ms |
| 8 → 4 | 0.26 | — | 10 ms | 10 ms | < 5 ms | < 5 ms | < 5 ms |
| 10 → 4 | 0.26 | — | 20 ms | 5 ms | < 5 ms | 25 ms | 50 ms |

(5 ms bins, so values ≤ 5 ms mean "within one bin".)

- **Priority orders the poles.** VO, VI and BE settle in tens of ms, within a small factor of Morse's single-queue time constant. BK, which waits for every other AC, has a pole 10–40× slower, and its time constant grows with load faster than (1 − √ρ)⁻²: 35 → 50 → 260 → 490 ms. The pooled "all packets" delay is dominated by BK and BE near capacity, which is why a single pooled first-order model is meaningless here.
- **No overshoot.** The 100 ms-averaged response never exceeds the final value by more than the seed-to-seed noise: the poles are real, the plant is over-damped. A controller will not have to fight oscillation, only lag.
- **Up and down are different.** Every up-step is slower than the matching down-step (BK: 490 ms up, 25 ms down from 10 stations). Queues fill at the excess arrival rate but drain at the full service rate. This asymmetry is a nonlinearity a linear transfer function cannot capture; it is another argument for gain scheduling.

### 7.3 Frequency response and the quasi-static model

**Bode.** n(t) = 6.5 + 2.5 sin(ωt), i.e. 4 ↔ 9 stations, periods 5 s down to 0.05 s (ω = 1.3 – 126 rad/s), 100 seeds each. The gain is the amplitude of the delay's fundamental divided by the amplitude predicted by the steady-state curve f(n) at that ω, so a gain of 1 means "the network follows the load as if every instant were steady state".

![Bode](assets/img/final/fin_bode.png)

- **VO and VI follow the load up to about 2 Hz** (gain 0.88–0.91 at 12.6 rad/s, 0.6–0.65 at 126 rad/s, phase within −25°). VI's −3 dB corner is at 48 rad/s (τ ≈ 20 ms), the same order as its t₆₃ in §7.2.
- **BE and BK are low-pass filters with lower corners**: BE's −3 dB corner is at 14 rad/s (gain 0.76 at 12.6 rad/s), BK's at 1.6 rad/s (gain 0.41 at 6.3 rad/s and 0.06 at 126 rad/s). BK averages everything faster than about one second.
- **Time of day is far below every corner.** One day is ω = 7·10⁻⁵ rad/s, five decades below the slowest corner. For n(t) driven by user arrivals over hours, the network is **quasi-static**: at every moment it sits on its steady-state curve f(n). Adapting EDCA to time of day needs only a lookup on the current load, not a dynamic controller.
- **Bursts sit at the corners.** The MMPP ON/OFF cycle (0.1 s / 0.3 s, ω ≈ 15–60 rad/s) and a video frame interval (16.7 ms, 376 rad/s) are at or above the VI and BE corners. That is the regime where the averaging matters and where the arrival process changes the answer (§6.2).

**Quasi-static (Hammerstein) prediction of MMPP.** If the queues follow the load instantly, the MMPP's performance is the Poisson curve averaged over the instantaneous load: E[f(λ_ON or λ_OFF)] rather than f(E[λ]). Because f is convex near capacity, Jensen's inequality says the average is *worse* than f at the mean.

![MMPP quasi-static](assets/img/final/fin_mmpp_qs.png)

| n | VI on time: f(mean load) | quasi-static E[f] | MMPP measured | BK loss: E[f] | MMPP measured |
|---|---|---|---|---|---|
| 6 | 1.000 | 0.980 | **0.984** | 0.028 | 0.000 |
| 8 | 0.990 | 0.865 | **0.897** | 0.180 | 0.016 |
| 9 | 0.966 | 0.756 | **0.779** | 0.310 | 0.135 |
| 10 | 0.870 | 0.616 | **0.595** | 0.458 | 0.445 |

- **For VI the quasi-static model is within 2–3 points** up to n = 10, from steady-state curves alone (f at the mean load misses by up to 27 points): the MMPP's lost capacity (8 → 5) is entirely the Jensen gap of a convex curve.
- **For BK it over-predicts loss** (0.18 vs 0.016 at n = 8, 0.31 vs 0.135 at n = 9), until the two meet at n = 10, where BK is lost either way: BK's pole (hundreds of ms) is slower than the 100 ms ON period, so BK sees the *average* load, not the instantaneous one. The truth lies between f(mean) and E[f], exactly as a low-pass filter between the load and the output predicts.
- **It fails beyond n = 10** (VI measured 0.13 vs 0.33 at n = 12): there the ON periods push the network into overload, and the backlog carries over into OFF periods: memory the quasi-static model does not have.

So the rule is: **a class whose time constant is shorter than the burst duration sees the instantaneous load (use E[f]); a class whose time constant is longer sees the average (use f(mean)).** The time constants come from §7.2.

### 7.4 Closed loop: gain-scheduled EDCA over a compressed day

**Setup.** A compressed day: n(t) = 7 + 5 sin(2πt / 120 s), rounded, so 2 ↔ 12 active stations over 120 s, application traffic. The compression is safe: one period of 120 s is ω = 0.05 rad/s, still more than two decades below the slowest corner of §7.3, so the network sees it as quasi-static, just as it would a real day.

**Policies:**
- every static set;
- two gain-scheduled controllers. Each estimates the channel busy fraction every 100 ms (EWMA, α = 0.3) and switches every station's EDCA set between the default (low load) and a searched set (high load) at a busy fraction of 0.6 ± 0.05:
  - default ↔ application-optimal;
  - default ↔ Poisson-optimal.

**Seeds.** 100 seeds for every policy (700 runs).

![Compressed day](assets/img/final/fin_day.png)

*Top: n(t), and for seed 1 the controller's busy-fraction estimate and its mode. Middle: share of VI packets late or lost per 0.5 s bin (ensemble over seeds). Bottom: BE mean delay.*

| Policy | Seeds | Runs that collapse at the peak | VI frames on time (day) | VO 95th pct | BK loss | Goodput |
|---|---|---|---|---|---|---|
| 802.11e default | 100 | 100 / 100 | 0.630 | 5.4 ms | 46 % | 14.3 Mb/s |
| saturation-optimal | 100 | 100 / 100 (from n ≈ 9) | 0.390 | 20.9 ms | 55 % | 10.3 Mb/s |
| MMPP-optimal | 100 | 73 / 100 | 0.805 | 3.5 ms | 33 % | 15.0 Mb/s |
| application-optimal | 100 | 49 / 100 | 0.886 | 2.3 ms | 17 % | 15.6 Mb/s |
| **Poisson-optimal** | 100 | **12 / 100** | **0.973** | 1.4 ms | 15 % | 15.9 Mb/s |
| controller, default ↔ application-opt. | 100 | 45 / 100 | 0.895 | 2.2 ms | 16 % | 15.7 Mb/s |
| controller, default ↔ Poisson-opt. | 100 | 11 / 100 | 0.971 | 1.5 ms | 15 % | 15.9 Mb/s |

(A run "collapses" if in any 3 s window more than half of its VI packets are late or lost. Per window the share is bimodal: thresholds of 0.5 and 0.8 give identical counts, and only about 1 % of windows fall between 0.2 and 0.8.)

**Findings:**

1. **The peak decides the day, and the peak is bistable.** Below about 10 stations every searched set meets the targets and the curves coincide. At 11–12 stations a run either stays near 1 % late VI packets or flips, at a random moment, to almost 100 %, and stays there until n falls back to about 10. That is a metastable congestion collapse: once the queues hold a backlog, the extra contention keeps them full. It is a hysteresis loop, and a quasi-static model cannot have it.
2. **Hysteresis costs more than Jensen.** For the default set, the quasi-static prediction (the load curve f(n) averaged over the day's n(t)) gives VI on-time 0.828, already far below the 0.9999 at the mean load n̄ = 7: Jensen's gap. The measured day is 0.630. The extra 0.20 is the hysteresis: the collapse persists while the load decreases.
3. **The best policy is the one with the most margin at the peak, not the one with the best average.** The Poisson-optimal set, searched at the hardest load, collapses in 12 of 100 runs. The application-optimal set, searched at 10 stations of exactly this traffic, collapses in 49 of 100 (Fisher exact test p ≈ 10⁻⁸). The MMPP-optimal set collapses in 73 of 100, and the default and the saturation-optimal set in every run.
4. **Gain scheduling adds nothing here.** Each controller is never better than its own high-load set: 11 vs 12 and 45 vs 49 collapses out of 100 (Fisher exact test p ≈ 1.0 and 0.67, so no difference either way). It switches about six times per day, at about n = 8 (busy 0.65), long before the peak, so at the peak it *is* the static set. Below the switch point all sets meet the targets, so the default's only advantage at low load is BE delay, which is a few ms. §7.3 predicted this: the day is quasi-static, so a fixed set chosen for the peak is enough. A controller pays only where the load changes as fast as the network's poles, and that is the MMPP time scale (≈ 0.1 s), which an EWMA of 100 ms samples cannot follow.

So the control-theoretic answer to "when should EDCA adapt?" is:
- **not to time of day:** a fixed set chosen for margin at the peak is enough;
- **to bursts and to the collapse:** these happen at the time scale of the poles. Avoiding the collapse needs margin (or admission control), not a faster parameter switch.

### 7.5 λ(t): the same load through the per-station rate

**Why a second form of time variation.** §7.4 carries the time-of-day load as n(t), more users. The A1 formulation carried it as a per-user rate λ₁(t), busier users. For a contention MAC the two are not the same: at equal total load, n(t) changes the number of contenders and λ(t) does not.

**How λ(t) is applied.** The scenario's `--rateProfile const | step | sine` keeps n fixed and scales every station's rate by r(t):

| Model | AC | How r(t) applies |
|---|---|---|
| Poisson / MMPP | all | arrivals are thinned: generated at r_max·λ, each kept with probability r(t)/r_max |
| application | VO | unchanged: a codec does not speed up |
| application | VI | 60 fps, frame size × r(t), like adaptive bitrate |
| application | BE | object rate × r(t), by thinning |
| application | BK | CBR rate × r(t) |

At r = 1 the output is byte-identical to the n-only runs, so all earlier results stand.

**Steady state: 12 stations at r = n_eq / 12, against n_eq stations at full rate** (4,400 runs, 100 seeds):

![Stations vs rate](assets/img/final/fin_ratecurve.png)

*Solid: load carried by n stations at full rate. Dashed: the same load carried by 12 stations at a reduced rate.*

| QoS capacity [station-equivalents] | via stations | via rate (12 STAs) |
|---|---|---|
| Poisson, default | 8 | 7 |
| Poisson, Poisson-optimal | 9 | 8 † |
| application, default | 8 | 8 |
| application, Poisson-optimal | 10 | 10 |

† A borderline miss: VI on time 0.990 vs 0.993 at 9 station-equivalents, just under the 0.99 target.

- **Below capacity the two routes are the same plant.** Up to 10 station-equivalents the routes agree: VI on-time within 0.04 and BE delay within about 30 %. The busy fraction agrees within 0.02 under Poisson; under application traffic the 12 stations' unscaled voice adds up to 0.04. The aggregate load is what matters, so the quasi-static analysis of §7.3 can use either.
- **At the edge, contenders matter for the default set.** At 11 station-equivalents, 12 stations at 11/12 rate collapse much more often than 11 full-rate stations. VI on-time is 0.32 vs 0.78 (application) and 0.18 vs 0.35 (Poisson). One more contender at the same load is enough to tip the default's small VO/VI windows into the collapse of §7.4.
- **The Poisson-optimal set removes that sensitivity.** Both routes agree to within 0.01 of VI on-time at every load: with VI's window at 15–15, the extra contender costs nothing.

**Compressed day through λ(t)** (800 runs, 100 seeds). This is the same aggregate load as the n(t) day at every moment, carried two ways: 12 stations with r(t) from 1/6 to 1, or 7 heavier stations with r(t) from 2/7 to 12/7.

![λ(t) day](assets/img/final/fin_rateday.png)

| Policy | n(t) day: runs collapsed | λ(t) day, 12 STAs | λ(t) day, 7 STAs | VI on-time: n(t) / 12 STAs / 7 STAs |
|---|---|---|---|---|
| 802.11e default | 100 / 100 | 100 / 100 | **0 / 100** | 0.630 / 0.750 / **0.984** |
| saturation-optimal | 100 / 100 | 100 / 100 | — | 0.390 / 0.577 / — |
| Poisson-optimal | 12 / 100 | 2 / 100 | 0 / 100 | 0.973 / 0.995 / 0.999 |
| application-optimal | 49 / 100 | 29 / 100 | — | 0.886 / 0.954 / — |
| controller, default ↔ application-opt. | 45 / 100 | 30 / 100 | — | 0.895 / 0.954 / — |
| controller, default ↔ Poisson-opt. | 11 / 100 | 5 / 100 | — | 0.971 / 0.991 / — |

**Findings:**

1. **Fewer, busier stations do not collapse; more, lighter ones do.** With the default set, 7 stations carrying the full peak never collapse (0 / 100, VI 0.984). 12 stations carrying the same load always do (100 / 100; Fisher p < 10⁻⁵⁰). At the peak, the number of contenders, not the offered load, decides whether EDCA survives. So a λ(t)-only model of the busy hour, as in A1, *understates* the risk when the busy hour means more users.
2. **The 12-station λ(t) day collapses less often than the n(t) day.** With 100 seeds the difference is significant for the Poisson-optimal set (2 vs 12 of 100, p ≈ 0.01), the application-optimal set (29 vs 49, p ≈ 0.006) and its controller (30 vs 45, p ≈ 0.04); only the Poisson-optimal controller's difference (5 vs 11, p ≈ 0.19) is not. The likely reason is exposure: the rounded n(t) holds exactly 12 stations for 17 s, while the continuous λ(t) averages about 11.8 station-equivalents over the same 17 s, and collapse is very convex in load near the edge.
3. **The policy ranking does not change.** Saturation-optimal is worst, Poisson-optimal is best (2 / 100 collapses with 12 stations, none with 7), and neither controller beats its own high-load set. The conclusions of §6.5 and §7.4 hold for both forms of time variation.
4. **For control:** the load the network sees at daily time scales is the product n·r, and is quasi-static either way. The *stability margin* at the peak, however, depends on n: for the default set, adding one contender (11 → 12 stations at the same load) moves the collapse threshold down by about one station-equivalent, while a set with a wide enough VI window does not move at all.

## 8. Limitations

**Network**
- **One BSS, uplink only, ideal channel.** No hidden nodes, no frame errors, no downlink, no co-channel interference. Real APs carry most of the traffic downlink, through one EDCA queue set at the AP, which this setup does not exercise.
- **Legacy EDCA.** 802.11a at 54 Mb/s with TXOP limit 0 and no aggregation. 802.11n/ac/ax send A-MPDUs with block ACK and use TXOP limits, and 802.11ax adds OFDMA and the MU-EDCA set. The *direction* of the findings (the saturation set's errors, the BE/BK order, the pole ordering) should carry over; the station counts will not.
- **No transport layer.** BE is open-loop. Web traffic over TCP would back off under delay, which softens BE's bursts and probably reduces the gain from moving BE below BK.

**Traffic**
- **Synthetic models.** Brady's talkspurt statistics are from 1969 telephony, the XR model is 3GPP's, and the Pareto web model is generic. No trace-driven traffic was used.
- **Spec deviations in the application models** (§4.2). Only the VI frame/jitter model and VO's G.711 frame and talkspurt statistics come from a specification or a classic measurement. The VO comfort-noise interval is AMR's, not G.711's; no IP/UDP header is carried, so every packet is 28 B shorter than on a real network (≈ 14 % of a voice frame, < 2 % of a video packet); the XR rate is scaled down 20–40× from 3GPP's; and BE's ON/OFF periods, object-size range and every class's mean rate are design choices, not measured values.
- **One mean rate.** Per-station traffic is the same in every run (2.5 Mb/s), and n is the only load knob. Heterogeneous stations, such as some video-only and some web-only, are not tested.

**Search and statistics**
- **Local optimum.** Greedy coordinate ascent on a grid, from the default, with 3 common seeds and 10 s runs. The optima are local, and a different start or a different objective weight could find other sets. The retry limit and σ (`CwGrowthFactor`, made available in A4) were not searched.
- **Design load.** Each set is tuned at one load, and the QoS capacity is evaluated on a coarse grid (no n = 5 in the cross-evaluation).
- **Seeds.** Every evaluation point uses 100 seeds, so the 95 % intervals are narrow, but the search itself ran on only 3 common seeds and 10 s runs: the searched sets were chosen on noisier estimates than those used to evaluate them. Near capacity, single runs can collapse (§7.4), so the seed means there are averages over two very different outcomes; a capacity that sits on a target (application traffic, BK loss 5.4 % at n = 9) can move by one station with the seed set.
- **Subjective targets and objective.** The QoS targets are the A3 choices. BE has no target, so the optima are free to push BE's delay up (§6.5), and J's weights (100 per unit violation, 0.01 per ms of BE delay) set that trade-off.

**Control-theoretic analysis**
- **Local linearization.** The plant is strongly nonlinear: gains change with n, up-steps and down-steps differ, and it has a metastable collapse. Gains, poles and Bode plots therefore describe it only near one operating point.
- **Morse's formula** is an M/M/1 relaxation time. It is used for order of magnitude only.
- **Bode.** The Bode gain is the gain of the fundamental (a describing function), not a linear transfer function.
- **Time resolution.** The step response has 5 ms bins, so t₆₃ below 5 ms is not resolved.
- **Controller.** Only one structure was tried: two sets, one busy-fraction threshold (0.6) and a hysteresis of 0.05. Its threshold, period and EWMA weight were not tuned.
- **Collapse statistics.** These rest on 100 seeds per policy. Poisson- vs application-optimal (p ≈ 10⁻⁸), 7 vs 12 stations (p < 10⁻⁵⁰) and n(t) vs λ(t) for most policies (p ≈ 0.006–0.04) are significant; controller vs its own high-load set is not.
- **λ(t) mapping.** How a rate change applies is a modelling choice: voice is unchanged, video scales its frame size (adaptive bitrate) and the other classes scale their arrival rate. Another mapping, such as more video frames per second, would load the MAC differently.

## 9. Conclusion

- **Research question.** The saturation-optimal EDCA set is not the best under realistic, non-saturated traffic: it is the worst of the five sets, losing one to two stations of QoS capacity against the 802.11e default.
- **What decides it.** It is decided less by packet lengths than by *when* traffic arrives and by *how each class behaves*: video frames, heavy-tailed web objects and smooth background traffic. Every non-saturated optimum puts BE below BK, the reverse of the default.
- **Control-theoretic view.** It explains the results and sets the design rules:
  - the knobs' signs flip between operating regimes;
  - priority orders the poles, from tens of ms for VO and VI to hundreds of ms for BK;
  - a time-of-day load is quasi-static, so a fixed set or a lookup on load suffices, while bursts sit at the corner frequencies, where averaging over the instantaneous load (Jensen) predicts the loss of capacity;
  - near capacity the network is bistable.

  The practical consequence: choose the EDCA set for margin against collapse at peak load. The set searched under the hardest model (Poisson) did that best, and a switching controller adds nothing on top of it.
- **Time-varying load.** Carried as more users (n(t)) or as busier users (λ(t)), it gives the same picture below capacity. At the peak, more contenders at the same load are what tip the default set into collapse. A busy-hour model that only scales the rate per user, as A1 did, underestimates that risk.

## References

1. Z. Kong, D. H. K. Tsang, B. Bensaou, and D. Gao, "Performance analysis of IEEE 802.11e contention-based channel access," *IEEE J. Sel. Areas Commun.*, vol. 22, no. 10, pp. 2095–2106, Dec. 2004, doi: 10.1109/JSAC.2004.836019.
2. Y. Xiao, "Performance analysis of priority schemes for IEEE 802.11 and IEEE 802.11e wireless LANs," *IEEE Trans. Wireless Commun.*, vol. 4, no. 4, pp. 1506–1515, Jul. 2005, doi: 10.1109/TWC.2005.850328.
3. G. Bianchi, "Performance analysis of the IEEE 802.11 distributed coordination function," *IEEE J. Sel. Areas Commun.*, vol. 18, no. 3, pp. 535–547, Mar. 2000.
4. IEEE Std 802.11-2020, clause 10 (EDCA channel access) and the default EDCA Parameter Set values for OFDM PHYs.
5. ns-3 Network Simulator, release 3.48, Wi-Fi module documentation, https://www.nsnam.org/.
6. A. Banchs and L. Vollero, "Throughput analysis and optimal configuration of 802.11e EDCA," *Computer Networks*, vol. 50, no. 11, pp. 1749–1768, 2006.
7. D. Malone, K. Duffy, and D. Leith, "Modeling the 802.11 distributed coordination function in nonsaturated heterogeneous conditions," *IEEE/ACM Trans. Netw.*, vol. 15, no. 1, pp. 159–172, Feb. 2007.
8. I. Tinnirello and G. Bianchi, "Rethinking the IEEE 802.11e EDCA performance modeling methodology," *IEEE/ACM Trans. Netw.*, vol. 18, no. 2, pp. 540–553, Apr. 2010.
9. G. Boggia, P. Camarda, L. A. Grieco, and S. Mascolo, "Feedback-based control for providing real-time services with the 802.11e MAC," *IEEE/ACM Trans. Netw.*, vol. 15, no. 2, pp. 323–333, Apr. 2007, doi: 10.1109/TNET.2007.892881.
10. P. Patras, A. Banchs, P. Serrano, and A. Azcorra, "A control-theoretic approach to distributed optimal configuration of 802.11 WLANs," *IEEE Trans. Mobile Comput.*, vol. 10, no. 6, pp. 897–910, Jun. 2011, doi: 10.1109/TMC.2010.231.
11. P. M. Morse, "Stochastic properties of waiting lines," *Operations Research*, vol. 3, no. 3, pp. 255–261, 1955.
12. P. T. Brady, "A model for generating on-off speech patterns in two-way conversation," *Bell Syst. Tech. J.*, vol. 48, no. 7, pp. 2445–2472, 1969.
13. M. E. Crovella and A. Bestavros, "Self-similarity in World Wide Web traffic: evidence and possible causes," *IEEE/ACM Trans. Netw.*, vol. 5, no. 6, pp. 835–846, Dec. 1997.
14. 3GPP TR 38.838, "Study on XR (Extended Reality) evaluations for NR," Release 17, 2021, §5.1 (XR traffic model: frame rate, frame-size and jitter distributions).
15. ITU-T Rec. G.114, "One-way transmission time," 2003.
16. ITU-T Recommendation G.711, "Pulse code modulation (PCM) of voice frequencies," 1988.
17. 3GPP TS 26.093, "Mandatory speech codec speech processing functions; AMR speech codec; Source controlled rate operation" (SID update every 8 frames = 160 ms).

---

## Link to submission files

- **Presentation:** [final-M11402804-AhmadRifqi.pptx](assets/ppt/final-M11402804-AhmadRifqi.pptx)
- **Recordings:** [Presentation recordings](https://drive.google.com/file/d/1J8E4JPbwT0wpJHatzJwcpfIwD2qo4WSe/view?usp=sharing)
- **Rehearsal:** PowerPoint Speaker Coach, 26 slides in 8:59 at 118 words/min.

![Rehearsal report 1](assets/img/rehearse/final-rehearse-pic1.png)

![Rehearsal report 2](assets/img/rehearse/final-rehearse-pic2.png)
