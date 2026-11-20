/*
 * Final project — IEEE 802.11e EDCA with four traffic classes, variable packet lengths and
 * five traffic models, built on the A4 Kong et al. scenario (codes/a4/kong-edca.cc).
 *
 * Network (kept from A4): infrastructure BSS, 1 AP + N stations within 5 m, ideal channel,
 * uplink only, every station runs one flow per access category. What changes:
 *   - four ACs per station instead of two: VO (UP 6), VI (UP 5), BE (UP 0), BK (UP 1)
 *   - IEEE 802.11a OFDM, 54 Mb/s data, 24 Mb/s control, no RTS/CTS, TXOP limit 0
 *     (802.11b at 11 Mb/s cannot carry a video flow per station; see the report)
 *   - per-class message sizes (variable packet length), messages > 1400 B are split
 *   - traffic model --traffic:
 *       sat      every AC always backlogged (the papers' assumption)
 *       poisson  Poisson message arrivals
 *       mmpp     2-state MMPP message arrivals (ON/OFF sojourns exponential)
 *       real     application models: VO Brady talkspurts (20 ms G.711 + SID), VI 3GPP XR
 *                video (A2: 60 fps, Gaussian frame size, jitter), BE heavy-tailed ON/OFF web,
 *                BK rate-limited CBR backup
 *     All non-saturated models use the same mean rate and the same message-size distribution
 *     per class, so only the arrival process differs.
 *   - EDCA policy from the command line: --edca="cwmin,cwmax,aifsn/..." for VO/VI/BE/BK
 *   - number of active stations n(t): const, step or sine (for the control-theory runs);
 *     inactive stations stay associated and simply generate nothing
 *   - per-station rate lambda(t) = r(t) * lambda with n fixed: --rateProfile const | step | sine
 *   - optional gain-scheduled controller: re-programs every station's EDCA set from an
 *     EWMA estimate of the channel-busy fraction
 *
 * Metrics (statistics over messages sent in [warmup, simTime], the run continues for a 0.6 s
 * drain so late packets can still arrive or expire):
 *   per AC: offered and delivered Mb/s, loss, mean / p95 / p99 delay (send -> AP receive),
 *   budget violations (late or lost; VO 20 ms, VI 10 ms), mean MAC access delay
 *   (head-of-line -> ACK, the papers' delay), VI frame-level on-time ratio (all packets of a
 *   frame within 10 ms).
 *   --tsCsv=<file> writes a time series per --binMs (by send time) for the transient runs.
 *
 * Run:  ./ns3 run "mm-edca --traffic=real --nSta=8 --seed=1"
 */
#include "ns3/core-module.h"
#include "ns3/mobility-module.h"
#include "ns3/network-module.h"
#include "ns3/wifi-module.h"

#include <algorithm>
#include <cmath>
#include <fstream>
#include <map>
#include <sstream>

using namespace ns3;

NS_LOG_COMPONENT_DEFINE("FinalMmEdca");

namespace
{
enum Ac
{
    VO = 0,
    VI = 1,
    BE = 2,
    BK = 3
};

const char* AC_NAME[4] = {"VO", "VI", "BE", "BK"};
const uint8_t AC_UP[4] = {6, 5, 0, 1};
const char* AC_TXOP[4] = {"VO_Txop", "VI_Txop", "BE_Txop", "BK_Txop"};
const uint32_t MAX_PAYLOAD = 1400;

int
AcOfTid(uint8_t tid)
{
    switch (tid)
    {
    case 6:
    case 7:
        return VO;
    case 4:
    case 5:
        return VI;
    case 1:
    case 2:
        return BK;
    default:
        return BE;
    }
}

// ------------------------------------------------------------------ packet tag
class TxTag : public Tag
{
  public:
    uint32_t sta{0};
    uint8_t ac{0};
    int64_t sendNs{0};
    uint32_t msg{0};

    static TypeId GetTypeId()
    {
        static TypeId tid = TypeId("FinalTxTag").SetParent<Tag>().AddConstructor<TxTag>();
        return tid;
    }

    TypeId GetInstanceTypeId() const override
    {
        return GetTypeId();
    }

    uint32_t GetSerializedSize() const override
    {
        return 4 + 1 + 8 + 4;
    }

    void Serialize(TagBuffer i) const override
    {
        i.WriteU32(sta);
        i.WriteU8(ac);
        i.WriteU64(static_cast<uint64_t>(sendNs));
        i.WriteU32(msg);
    }

    void Deserialize(TagBuffer i) override
    {
        sta = i.ReadU32();
        ac = i.ReadU8();
        sendNs = static_cast<int64_t>(i.ReadU64());
        msg = i.ReadU32();
    }

    void Print(std::ostream& os) const override
    {
        os << "sta=" << sta << " ac=" << int(ac) << " msg=" << msg;
    }
};

// ------------------------------------------------------------------ configuration
struct EdcaSet
{
    uint32_t cwMin[4];
    uint32_t cwMax[4];
    uint32_t aifsn[4];
};

EdcaSet
ParseEdca(const std::string& s)
{
    EdcaSet e{};
    std::stringstream ss(s);
    std::string part;
    int ac = 0;
    while (std::getline(ss, part, '/') && ac < 4)
    {
        unsigned a;
        unsigned b;
        unsigned c;
        NS_ABORT_MSG_IF(std::sscanf(part.c_str(), "%u,%u,%u", &a, &b, &c) != 3,
                        "bad --edca part: " << part);
        e.cwMin[ac] = a;
        e.cwMax[ac] = b;
        e.aifsn[ac] = c;
        ++ac;
    }
    NS_ABORT_MSG_IF(ac != 4, "--edca needs four cwmin,cwmax,aifsn groups (VO/VI/BE/BK)");
    return e;
}

std::string g_traffic = "real";
bool g_fixedSize = false;
double g_rateMbps[4] = {0.0, 1.5, 0.5, 0.5}; // VO rate follows from the voice model
double g_trafficStart = 2.0;
double g_warmup = 3.0;
double g_simTime = 23.0;
double g_budgetMs[4] = {20.0, 10.0, 0.0, 0.0};
// MMPP: mean ON / OFF sojourn (s) and OFF/ON rate ratio
double g_mmppOn = 0.1;
double g_mmppOff = 0.3;
double g_mmppKappa = 0.1;
// web (BE real): Pareto ON/OFF periods
double g_webAlpha = 1.4;
double g_webOnMean = 0.2;
double g_webOffMean = 0.6;
// message-size models
double g_viFps = 60.0;
double g_beParetoAlpha = 1.5;
double g_beParetoXm = 4000.0;
double g_beParetoCap = 200000.0;
uint32_t g_satBacklog = 5; // saturated mode: keep this many packets queued per AC

// n(t)
std::string g_nProfile = "const";
uint32_t g_nSta = 8;
uint32_t g_nLow = 4;
uint32_t g_nHigh = 8;
double g_stepAt = 12.0;
double g_period = 10.0;

uint32_t
ActiveStations(double t)
{
    if (g_nProfile == "step")
    {
        return t < g_stepAt ? g_nLow : g_nHigh;
    }
    if (g_nProfile == "sine")
    {
        double mid = 0.5 * (g_nLow + g_nHigh);
        double amp = 0.5 * (double(g_nHigh) - double(g_nLow));
        double v = mid + amp * std::sin(2 * M_PI * (t - g_trafficStart) / g_period);
        return static_cast<uint32_t>(std::lround(v));
    }
    return g_nSta;
}

// lambda(t): per-station rate multiplier r(t), with n fixed (--rateProfile)
//   const: r = --rate;  step: rLow -> rHigh at --stepAt;  sine: between rLow and rHigh with
//   --period, same phase as the n(t) sine. Poisson/MMPP (all ACs) and the web model are thinned
//   (generate at r_max, keep with r(t)/r_max); XR video keeps 60 fps and scales the frame size
//   (adaptive bitrate); background CBR scales its rate; voice in the application model is
//   unchanged (a codec does not speed up).
std::string g_rateProfile = "const";
double g_rate = 1.0;
double g_rLow = 0.5;
double g_rHigh = 1.0;

double
RateFactor(double t)
{
    if (g_rateProfile == "step")
    {
        return t < g_stepAt ? g_rLow : g_rHigh;
    }
    if (g_rateProfile == "sine")
    {
        double mid = 0.5 * (g_rLow + g_rHigh);
        double amp = 0.5 * (g_rHigh - g_rLow);
        return mid + amp * std::sin(2 * M_PI * (t - g_trafficStart) / g_period);
    }
    return g_rate;
}

double
RateMax()
{
    return g_rateProfile == "const" ? g_rate : std::max(g_rLow, g_rHigh);
}

// ------------------------------------------------------------------ random variables
Ptr<UniformRandomVariable> g_u;
Ptr<ExponentialRandomVariable> g_exp;
Ptr<NormalRandomVariable> g_jitterMs;

double
Uniform01()
{
    return g_u->GetValue(0.0, 1.0);
}

double
Exp(double mean)
{
    return -mean * std::log(1.0 - Uniform01());
}

double
TruncNormal(double mean, double sd, double lo, double hi)
{
    for (;;)
    {
        // Box-Muller from the shared stream, so every draw depends only on the seed
        double u1 = std::max(1e-12, Uniform01());
        double u2 = Uniform01();
        double z = std::sqrt(-2 * std::log(u1)) * std::cos(2 * M_PI * u2);
        double v = mean + sd * z;
        if (v >= lo && v <= hi)
        {
            return v;
        }
    }
}

double
ParetoTrunc(double alpha, double xm, double cap)
{
    // inverse CDF of a Pareto truncated at cap
    double u = Uniform01();
    double r = std::pow(xm / cap, alpha);
    return xm / std::pow(1.0 - u * (1.0 - r), 1.0 / alpha);
}

double
ParetoTruncMean(double alpha, double xm, double cap)
{
    double r = std::pow(xm / cap, alpha);
    return alpha * std::pow(xm, alpha) / (alpha - 1.0) *
           (std::pow(xm, 1.0 - alpha) - std::pow(cap, 1.0 - alpha)) / (1.0 - r);
}

// Pareto period with the given mean (alpha > 1, untruncated)
double
ParetoPeriod(double alpha, double mean)
{
    double xm = mean * (alpha - 1.0) / alpha;
    return xm / std::pow(1.0 - Uniform01(), 1.0 / alpha);
}

const double VO_TALK = 172; // G.711 20 ms + RTP
const double VO_SID = 22;   // comfort-noise SID frame
const double VO_ON = 1.0;   // Brady: mean talkspurt (s)
const double VO_OFF = 1.35; // mean silence (s)

double
VoMsgRate()
{
    double pOn = VO_ON / (VO_ON + VO_OFF);
    return pOn * 50.0 + (1 - pOn) * 6.25;
}

double
VoSidShare()
{
    double pOn = VO_ON / (VO_ON + VO_OFF);
    return (1 - pOn) * 6.25 / VoMsgRate();
}

double
MeanMsgBytes(int ac)
{
    switch (ac)
    {
    case VO:
        return (1 - VoSidShare()) * VO_TALK + VoSidShare() * VO_SID;
    case VI:
        return g_rateMbps[VI] * 1e6 / 8.0 / g_viFps;
    case BE:
        return ParetoTruncMean(g_beParetoAlpha, g_beParetoXm, g_beParetoCap);
    default:
        return 800.0;
    }
}

double
MsgRate(int ac)
{
    if (ac == VO)
    {
        return VoMsgRate();
    }
    if (ac == VI)
    {
        return g_viFps;
    }
    return g_rateMbps[ac] * 1e6 / 8.0 / MeanMsgBytes(ac);
}

double g_meanPkt[4]; // mean packet size per AC, for --fixedSize

double
MeanPacketBytes(int ac)
{
    // Monte Carlo over the message model: mean size of the packets a message is split into
    double bytes = 0;
    double pkts = 0;
    for (int i = 0; i < 200000; ++i)
    {
        double m;
        switch (ac)
        {
        case VO:
            m = (Uniform01() < VoSidShare()) ? VO_SID : VO_TALK;
            break;
        case VI: {
            double mu = MeanMsgBytes(VI);
            m = TruncNormal(mu, 0.105 * mu, 0.5 * mu, 1.5 * mu);
            break;
        }
        case BE:
            m = ParetoTrunc(g_beParetoAlpha, g_beParetoXm, g_beParetoCap);
            break;
        default:
            m = g_u->GetValue(200.0, 1400.0);
        }
        bytes += std::round(m);
        pkts += std::ceil(std::round(m) / MAX_PAYLOAD);
    }
    return bytes / pkts;
}

uint32_t
DrawMsgBytes(int ac, bool voTalk = true)
{
    double m;
    switch (ac)
    {
    case VO:
        m = voTalk ? VO_TALK : VO_SID;
        break;
    case VI: {
        double mu = MeanMsgBytes(VI);
        m = TruncNormal(mu, 0.105 * mu, 0.5 * mu, 1.5 * mu);
        break;
    }
    case BE:
        m = ParetoTrunc(g_beParetoAlpha, g_beParetoXm, g_beParetoCap);
        break;
    default:
        m = g_u->GetValue(200.0, 1400.0);
    }
    return std::max<uint32_t>(1, static_cast<uint32_t>(std::lround(m)));
}

// ------------------------------------------------------------------ statistics
struct MsgRec
{
    uint16_t nPkts{0};
    uint16_t nRx{0};
    double maxDelay{0};
    double sendT{0};
};

struct AcStats
{
    uint64_t offBytes{0};
    uint64_t offPkts{0};
    uint64_t rxBytes{0};
    uint64_t rxPkts{0};
    std::vector<double> delays; // s, packets in the window that arrived
    std::vector<double> access; // s, MAC access delay samples
    uint64_t late{0};
    uint64_t dropRetry{0};
    uint64_t dropQueue{0};
    uint64_t dropOther{0};
};

AcStats g_st[4];
std::map<std::pair<uint32_t, uint32_t>, MsgRec> g_viMsgs; // (sta, msg) -> frame record
std::map<std::pair<uint32_t, int>, double> g_lastDone;    // (sta, ac) -> last ACK or drop

// time series
double g_binS = 0.1;
struct Bin
{
    uint64_t sent[4]{};
    uint64_t rx[4]{};
    double sumDelay[4]{};
    uint64_t late[4]{};
    uint32_t nActive{0};
    double busy{0};
};

std::vector<Bin> g_bins;

Bin&
BinAt(double t)
{
    auto i = static_cast<size_t>(std::max(0.0, t) / g_binS);
    if (i >= g_bins.size())
    {
        g_bins.resize(i + 1);
    }
    return g_bins[i];
}

bool
InWindow(double t)
{
    return t >= g_warmup && t <= g_simTime;
}

// ------------------------------------------------------------------ flows
struct Flow
{
    uint32_t sta{0};
    int ac{0};
    Ptr<Socket> sock;
    uint32_t nextMsg{0};
    bool on{false};      // MMPP / talkspurt / web state
    double stateEnd{0};  // end of the current ON/OFF period
    int64_t backlog{0};  // saturated mode: packets handed to the MAC and not finished
};

std::vector<Flow> g_flows; // index sta*4 + ac

void
SendMessage(Flow& f, uint32_t bytes)
{
    double now = Simulator::Now().GetSeconds();
    bool counted = InWindow(now);
    uint32_t msg = f.nextMsg++;
    std::vector<uint32_t> sizes;
    if (g_fixedSize && g_traffic != "sat")
    {
        // ablation: same offered bytes, every packet the class's mean packet size
        uint32_t ps = static_cast<uint32_t>(std::lround(g_meanPkt[f.ac]));
        uint32_t n = std::max<uint32_t>(1, static_cast<uint32_t>(std::lround(double(bytes) / ps)));
        sizes.assign(n, ps);
    }
    else
    {
        for (uint32_t left = bytes; left > 0;)
        {
            uint32_t sz = std::min(left, MAX_PAYLOAD);
            sizes.push_back(sz);
            left -= sz;
        }
    }
    if (f.ac == VI && counted)
    {
        MsgRec& r = g_viMsgs[{f.sta, msg}];
        r.nPkts = sizes.size();
        r.sendT = now;
    }
    for (uint32_t sz : sizes)
    {
        Ptr<Packet> p = Create<Packet>(sz);
        TxTag tag;
        tag.sta = f.sta;
        tag.ac = f.ac;
        tag.sendNs = Simulator::Now().GetNanoSeconds();
        tag.msg = msg;
        p->AddByteTag(tag);
        f.sock->Send(p);
        f.backlog++;
        if (counted)
        {
            g_st[f.ac].offBytes += sz;
            g_st[f.ac].offPkts++;
            BinAt(now).sent[f.ac]++;
        }
    }
}

bool
Active(const Flow& f)
{
    double now = Simulator::Now().GetSeconds();
    return now >= g_trafficStart && now <= g_simTime && f.sta < ActiveStations(now);
}

// thinning for a time-varying rate: arrivals are generated at RateMax(), keep this one?
bool
KeepArrival()
{
    if (g_rateProfile == "const")
    {
        return true;
    }
    return Uniform01() < RateFactor(Simulator::Now().GetSeconds()) / RateMax();
}

// Poisson / MMPP: one self-rescheduling generator per flow
void
StochasticArrival(uint32_t idx);

void
ScheduleStochastic(uint32_t idx)
{
    Flow& f = g_flows[idx];
    double lam = MsgRate(f.ac) * RateMax();
    if (g_traffic == "poisson")
    {
        Simulator::Schedule(Seconds(Exp(1.0 / lam)), &StochasticArrival, idx);
        return;
    }
    // MMPP: rate in the current state; a state change is memoryless, so re-draw at the boundary
    double pOn = g_mmppOn / (g_mmppOn + g_mmppOff);
    double lamOn = lam / (pOn + g_mmppKappa * (1 - pOn));
    double now = Simulator::Now().GetSeconds();
    for (;;)
    {
        double rate = f.on ? lamOn : g_mmppKappa * lamOn;
        double dt = Exp(1.0 / rate);
        if (now + dt <= f.stateEnd)
        {
            Simulator::Schedule(Seconds(now + dt - Simulator::Now().GetSeconds()),
                                &StochasticArrival, idx);
            return;
        }
        now = f.stateEnd;
        f.on = !f.on;
        f.stateEnd = now + Exp(f.on ? g_mmppOn : g_mmppOff);
    }
}

void
StochasticArrival(uint32_t idx)
{
    Flow& f = g_flows[idx];
    if (Simulator::Now().GetSeconds() > g_simTime)
    {
        return;
    }
    if (Active(f) && KeepArrival())
    {
        bool talk = f.ac != VO || Uniform01() >= VoSidShare();
        SendMessage(f, DrawMsgBytes(f.ac, talk));
    }
    ScheduleStochastic(idx);
}

// real application models
void
VoiceTick(uint32_t idx)
{
    Flow& f = g_flows[idx];
    double now = Simulator::Now().GetSeconds();
    if (now > g_simTime)
    {
        return;
    }
    while (now >= f.stateEnd)
    {
        f.on = !f.on;
        f.stateEnd += Exp(f.on ? VO_ON : VO_OFF);
    }
    if (Active(f))
    {
        SendMessage(f, DrawMsgBytes(VO, f.on));
    }
    Simulator::Schedule(Seconds(f.on ? 0.020 : 0.160), &VoiceTick, idx);
}

void
VideoFrame(uint32_t idx, uint32_t k, double t0)
{
    Flow& f = g_flows[idx];
    if (Simulator::Now().GetSeconds() > g_simTime)
    {
        return;
    }
    if (Active(f))
    {
        uint32_t bytes = DrawMsgBytes(VI);
        double r = RateFactor(Simulator::Now().GetSeconds());
        if (r != 1.0)
        {
            bytes = std::max<uint32_t>(1, static_cast<uint32_t>(std::lround(bytes * r)));
        }
        SendMessage(f, bytes);
    }
    // A2: periodic schedule plus independent jitter, |J| <= 4 ms, STD 2 ms
    double j = TruncNormal(0.0, 0.002, -0.004, 0.004);
    double tNext = t0 + (k + 1) / g_viFps + j;
    Simulator::Schedule(Seconds(std::max(0.0, tNext - Simulator::Now().GetSeconds())),
                        &VideoFrame, idx, k + 1, t0);
}

void
WebArrival(uint32_t idx)
{
    // heavy-tailed ON/OFF: Pareto ON and OFF periods, Poisson objects during ON
    Flow& f = g_flows[idx];
    double now = Simulator::Now().GetSeconds();
    if (now > g_simTime)
    {
        return;
    }
    double pOn = g_webOnMean / (g_webOnMean + g_webOffMean);
    double lamOn = MsgRate(BE) * RateMax() / pOn;
    if (f.on && now < f.stateEnd && Active(f) && KeepArrival())
    {
        SendMessage(f, DrawMsgBytes(BE));
    }
    for (;;)
    {
        if (f.on)
        {
            double dt = Exp(1.0 / lamOn);
            if (now + dt <= f.stateEnd)
            {
                Simulator::Schedule(Seconds(now + dt - Simulator::Now().GetSeconds()),
                                    &WebArrival, idx);
                return;
            }
            now = f.stateEnd;
            f.on = false;
            f.stateEnd = now + ParetoPeriod(g_webAlpha, g_webOffMean);
        }
        else
        {
            now = f.stateEnd;
            f.on = true;
            f.stateEnd = now + ParetoPeriod(g_webAlpha, g_webOnMean);
        }
    }
}

void
BackupTick(uint32_t idx)
{
    Flow& f = g_flows[idx];
    if (Simulator::Now().GetSeconds() > g_simTime)
    {
        return;
    }
    if (Active(f))
    {
        SendMessage(f, DrawMsgBytes(BK));
    }
    double r = std::max(0.01, RateFactor(Simulator::Now().GetSeconds()));
    Simulator::Schedule(Seconds(1.0 / (MsgRate(BK) * r)), &BackupTick, idx);
}

// saturated: keep g_satBacklog packets queued per AC; refilled on every ACK / drop
void
SatRefill(Flow& f)
{
    while (f.backlog < static_cast<int64_t>(g_satBacklog) && Active(f))
    {
        bool talk = f.ac != VO || Uniform01() >= VoSidShare();
        SendMessage(f, DrawMsgBytes(f.ac, talk));
    }
}

void
SatKick(uint32_t idx)
{
    SatRefill(g_flows[idx]);
    if (Simulator::Now().GetSeconds() < g_simTime)
    {
        Simulator::Schedule(MilliSeconds(50), &SatKick, idx); // re-arm after n(t) changes
    }
}

// ------------------------------------------------------------------ traces
void
OnRx(Ptr<const Packet> p, const Address&)
{
    TxTag tag;
    if (!p->FindFirstMatchingByteTag(tag))
    {
        return;
    }
    double sendT = tag.sendNs * 1e-9;
    double d = Simulator::Now().GetSeconds() - sendT;
    if (!InWindow(sendT))
    {
        return;
    }
    AcStats& s = g_st[tag.ac];
    s.rxBytes += p->GetSize();
    s.rxPkts++;
    s.delays.push_back(d);
    Bin& b = BinAt(sendT);
    b.rx[tag.ac]++;
    b.sumDelay[tag.ac] += d;
    if (g_budgetMs[tag.ac] > 0 && d * 1e3 > g_budgetMs[tag.ac])
    {
        s.late++;
        b.late[tag.ac]++;
    }
    if (tag.ac == VI)
    {
        auto it = g_viMsgs.find({tag.sta, tag.msg});
        if (it != g_viMsgs.end())
        {
            it->second.nRx++;
            it->second.maxDelay = std::max(it->second.maxDelay, d);
        }
    }
}

void
FinishMpdu(uint32_t sta, int ac)
{
    Flow& f = g_flows[sta * 4 + ac];
    f.backlog = std::max<int64_t>(0, f.backlog - 1);
    if (g_traffic == "sat")
    {
        SatRefill(f);
    }
}

void
OnAcked(uint32_t sta, Ptr<const WifiMpdu> mpdu)
{
    if (!mpdu->GetHeader().IsQosData())
    {
        return;
    }
    int ac = AcOfTid(mpdu->GetHeader().GetQosTid());
    double now = Simulator::Now().GetSeconds();
    double enq = mpdu->GetTimestamp().GetSeconds();
    auto key = std::make_pair(sta, ac);
    double hol = enq;
    auto it = g_lastDone.find(key);
    if (it != g_lastDone.end())
    {
        hol = std::max(hol, it->second);
    }
    if (InWindow(now))
    {
        g_st[ac].access.push_back(now - hol);
    }
    g_lastDone[key] = now;
    FinishMpdu(sta, ac);
}

void
OnDropped(uint32_t sta, WifiMacDropReason reason, Ptr<const WifiMpdu> mpdu)
{
    if (!mpdu->GetHeader().IsQosData())
    {
        return;
    }
    int ac = AcOfTid(mpdu->GetHeader().GetQosTid());
    double now = Simulator::Now().GetSeconds();
    if (InWindow(now))
    {
        if (reason == WIFI_MAC_DROP_REACHED_RETRY_LIMIT)
        {
            g_st[ac].dropRetry++;
        }
        else if (reason == WIFI_MAC_DROP_FAILED_ENQUEUE || reason == WIFI_MAC_DROP_EXPIRED_LIFETIME)
        {
            g_st[ac].dropQueue++;
        }
        else
        {
            g_st[ac].dropOther++;
        }
    }
    if (reason == WIFI_MAC_DROP_REACHED_RETRY_LIMIT)
    {
        g_lastDone[{sta, ac}] = now;
    }
    FinishMpdu(sta, ac);
}

uint32_t g_assoc = 0;

void
OnAssoc(Mac48Address)
{
    g_assoc++;
}

// channel-busy fraction, measured at the AP PHY
double g_busyAcc = 0; // busy time accumulated since the last sample

void
OnPhyState(Time start, Time duration, WifiPhyState state)
{
    if (state == WifiPhyState::IDLE || state == WifiPhyState::SLEEP || state == WifiPhyState::OFF)
    {
        return;
    }
    double s = start.GetSeconds();
    double e = s + duration.GetSeconds();
    g_busyAcc += duration.GetSeconds();
    // split over bins for the time series
    // integer bin index: a float boundary test can give a zero-length segment and never advance
    auto i = static_cast<size_t>(std::max(0.0, s) / g_binS);
    while (s < e)
    {
        double binEnd = (i + 1) * g_binS;
        double seg = std::min(e, binEnd) - s;
        if (seg > 0)
        {
            BinAt(i * g_binS + 0.5 * g_binS).busy += seg;
            s += seg;
        }
        ++i;
    }
}

// ------------------------------------------------------------------ EDCA programming
std::vector<Ptr<WifiNetDevice>> g_devs; // AP first, then stations

void
ApplyEdca(const EdcaSet& e)
{
    for (auto& dev : g_devs)
    {
        Ptr<WifiMac> mac = dev->GetMac();
        for (int ac = 0; ac < 4; ++ac)
        {
            PointerValue ptr;
            mac->GetAttribute(AC_TXOP[ac], ptr);
            auto txop = ptr.Get<QosTxop>();
            txop->SetMinCws({e.cwMin[ac]});
            txop->SetMaxCws({e.cwMax[ac]});
            txop->SetAifsns({static_cast<uint8_t>(e.aifsn[ac])});
            txop->SetTxopLimits({Seconds(0)});
        }
    }
}

// gain-scheduled controller: pick a stored EDCA set from an EWMA of the busy fraction
struct Controller
{
    bool enabled{false};
    double period{0.1};  // s
    double alpha{0.3};   // EWMA weight of the newest sample
    double threshold{0.6};
    double hysteresis{0.05};
    EdcaSet low{};
    EdcaSet high{};
    double est{0};
    int mode{0};
    double lastBusy{0};
    uint32_t switches{0};
} g_ctl;

std::ofstream g_ctlCsv;

void
ControllerTick()
{
    double now = Simulator::Now().GetSeconds();
    double sample = g_busyAcc / g_ctl.period;
    g_busyAcc = 0;
    g_ctl.est = g_ctl.alpha * sample + (1 - g_ctl.alpha) * g_ctl.est;
    int want = g_ctl.mode;
    if (g_ctl.mode == 0 && g_ctl.est > g_ctl.threshold + g_ctl.hysteresis)
    {
        want = 1;
    }
    else if (g_ctl.mode == 1 && g_ctl.est < g_ctl.threshold - g_ctl.hysteresis)
    {
        want = 0;
    }
    if (want != g_ctl.mode)
    {
        g_ctl.mode = want;
        ApplyEdca(want ? g_ctl.high : g_ctl.low);
        if (InWindow(now))
        {
            g_ctl.switches++;
        }
    }
    if (g_ctlCsv.is_open())
    {
        g_ctlCsv << now << "," << sample << "," << g_ctl.est << "," << g_ctl.mode << ","
                 << ActiveStations(now) << "\n";
    }
    if (now < g_simTime)
    {
        Simulator::Schedule(Seconds(g_ctl.period), &ControllerTick);
    }
}

double
Percentile(std::vector<double>& v, double q)
{
    if (v.empty())
    {
        return 0.0;
    }
    size_t k = static_cast<size_t>(std::ceil(q * v.size())) - 1;
    k = std::min(k, v.size() - 1);
    std::nth_element(v.begin(), v.begin() + k, v.end());
    return v[k];
}
} // namespace

int
main(int argc, char* argv[])
{
    uint32_t seed = 1;
    std::string edca = "3,7,2/7,15,2/15,1023,3/15,1023,7"; // 802.11e defaults for OFDM PHYs
    std::string edcaHigh = "";
    std::string tsCsv;
    std::string ctlCsv;
    double binMs = 100.0;
    uint32_t retryLimit = 7;
    std::string tag = "-";

    CommandLine cmd(__FILE__);
    cmd.AddValue("traffic", "sat | poisson | mmpp | real", g_traffic);
    cmd.AddValue("fixedSize", "Every packet the class's mean packet size (ablation)", g_fixedSize);
    cmd.AddValue("nSta", "Number of stations (max for step/sine)", g_nSta);
    cmd.AddValue("nProfile", "Active stations over time: const | step | sine", g_nProfile);
    cmd.AddValue("nLow", "step/sine: low number of active stations", g_nLow);
    cmd.AddValue("nHigh", "step/sine: high number of active stations", g_nHigh);
    cmd.AddValue("stepAt", "step: time of the step (s)", g_stepAt);
    cmd.AddValue("period", "sine: period (s)", g_period);
    cmd.AddValue("rateProfile", "Per-station rate r(t), n fixed: const | step | sine",
                 g_rateProfile);
    cmd.AddValue("rate", "const: per-station rate multiplier", g_rate);
    cmd.AddValue("rLow", "step/sine: low rate multiplier", g_rLow);
    cmd.AddValue("rHigh", "step/sine: high rate multiplier", g_rHigh);
    cmd.AddValue("seed", "RNG run number", seed);
    cmd.AddValue("edca", "cwmin,cwmax,aifsn for VO/VI/BE/BK", edca);
    cmd.AddValue("viMbps", "VI mean rate per station (Mb/s)", g_rateMbps[VI]);
    cmd.AddValue("beMbps", "BE mean rate per station (Mb/s)", g_rateMbps[BE]);
    cmd.AddValue("bkMbps", "BK mean rate per station (Mb/s)", g_rateMbps[BK]);
    cmd.AddValue("mmppOn", "MMPP mean ON sojourn (s)", g_mmppOn);
    cmd.AddValue("mmppOff", "MMPP mean OFF sojourn (s)", g_mmppOff);
    cmd.AddValue("mmppKappa", "MMPP OFF/ON rate ratio", g_mmppKappa);
    cmd.AddValue("simTime", "End of the statistics window (s)", g_simTime);
    cmd.AddValue("warmup", "Start of the statistics window (s)", g_warmup);
    cmd.AddValue("retryLimit", "Frame retry limit", retryLimit);
    cmd.AddValue("tsCsv", "Write a time series to this file", tsCsv);
    cmd.AddValue("binMs", "Time-series bin (ms)", binMs);
    cmd.AddValue("ctl", "Enable the gain-scheduled EDCA controller", g_ctl.enabled);
    cmd.AddValue("edcaHigh", "Controller: EDCA set used under high load", edcaHigh);
    cmd.AddValue("ctlThreshold", "Controller: busy-fraction threshold", g_ctl.threshold);
    cmd.AddValue("ctlAlpha", "Controller: EWMA weight", g_ctl.alpha);
    cmd.AddValue("ctlPeriod", "Controller: sampling period (s)", g_ctl.period);
    cmd.AddValue("ctlCsv", "Controller: log file", ctlCsv);
    cmd.AddValue("tag", "Free label copied to the output", tag);
    cmd.Parse(argc, argv);

    NS_ABORT_MSG_IF(g_traffic != "sat" && g_traffic != "poisson" && g_traffic != "mmpp" &&
                        g_traffic != "real",
                    "unknown --traffic");
    g_binS = binMs / 1e3;
    uint32_t nCreate = g_nSta;
    if (g_nProfile != "const")
    {
        nCreate = std::max(g_nSta, std::max(g_nLow, g_nHigh));
    }
    g_nSta = nCreate;

    Config::SetDefault("ns3::WifiMacQueue::MaxDelay",
                       TimeValue(g_traffic == "sat" ? Seconds(3600) : MilliSeconds(500)));

    RngSeedManager::SetSeed(1);
    RngSeedManager::SetRun(seed);
    g_u = CreateObject<UniformRandomVariable>();
    g_u->SetStream(1000);
    for (int ac = 0; ac < 4; ++ac)
    {
        g_meanPkt[ac] = MeanPacketBytes(ac);
    }

    NodeContainer ap;
    ap.Create(1);
    NodeContainer stas;
    stas.Create(nCreate);

    YansWifiChannelHelper channel = YansWifiChannelHelper::Default();
    YansWifiPhyHelper phy;
    phy.SetChannel(channel.Create());

    WifiHelper wifi;
    wifi.SetStandard(WIFI_STANDARD_80211a);
    wifi.SetRemoteStationManager("ns3::ConstantRateWifiManager",
                                 "DataMode", StringValue("OfdmRate54Mbps"),
                                 "ControlMode", StringValue("OfdmRate24Mbps"));

    WifiMacHelper mac;
    Ssid ssid("final");
    mac.SetType("ns3::StaWifiMac", "Ssid", SsidValue(ssid), "QosSupported", BooleanValue(true),
                "FrameRetryLimit", UintegerValue(retryLimit),
                "MaxMissedBeacons", UintegerValue(1000000));
    NetDeviceContainer staDevs = wifi.Install(phy, mac, stas);
    mac.SetType("ns3::ApWifiMac", "Ssid", SsidValue(ssid), "QosSupported", BooleanValue(true),
                "FrameRetryLimit", UintegerValue(retryLimit));
    NetDeviceContainer apDev = wifi.Install(phy, mac, ap);
    wifi.AssignStreams(apDev, 2000);
    wifi.AssignStreams(staDevs, 3000);

    g_devs.push_back(DynamicCast<WifiNetDevice>(apDev.Get(0)));
    for (uint32_t i = 0; i < nCreate; ++i)
    {
        g_devs.push_back(DynamicCast<WifiNetDevice>(staDevs.Get(i)));
    }
    EdcaSet base = ParseEdca(edca);
    ApplyEdca(base);
    if (g_ctl.enabled)
    {
        NS_ABORT_MSG_IF(edcaHigh.empty(), "--ctl needs --edcaHigh");
        g_ctl.low = base;
        g_ctl.high = ParseEdca(edcaHigh);
    }

    MobilityHelper mobility;
    Ptr<ListPositionAllocator> pos = CreateObject<ListPositionAllocator>();
    pos->Add(Vector(0, 0, 0));
    for (uint32_t i = 0; i < nCreate; ++i)
    {
        double a = 2 * M_PI * i / nCreate;
        pos->Add(Vector(5 * std::cos(a), 5 * std::sin(a), 0));
    }
    mobility.SetPositionAllocator(pos);
    mobility.SetMobilityModel("ns3::ConstantPositionMobilityModel");
    mobility.Install(ap);
    mobility.Install(stas);

    PacketSocketHelper packetSocket;
    packetSocket.Install(ap);
    packetSocket.Install(stas);

    for (int ac = 0; ac < 4; ++ac)
    {
        PacketSocketAddress local;
        local.SetSingleDevice(apDev.Get(0)->GetIfIndex());
        local.SetProtocol(ac + 1);
        Ptr<PacketSocketServer> server = CreateObject<PacketSocketServer>();
        server->SetLocal(local);
        server->TraceConnectWithoutContext("Rx", MakeCallback(&OnRx));
        ap.Get(0)->AddApplication(server);
        server->SetStartTime(Seconds(0));
    }

    g_flows.resize(nCreate * 4);
    for (uint32_t i = 0; i < nCreate; ++i)
    {
        for (int ac = 0; ac < 4; ++ac)
        {
            uint32_t idx = i * 4 + ac;
            Flow& f = g_flows[idx];
            f.sta = i;
            f.ac = ac;
            PacketSocketAddress remote;
            remote.SetSingleDevice(staDevs.Get(i)->GetIfIndex());
            remote.SetPhysicalAddress(apDev.Get(0)->GetAddress());
            remote.SetProtocol(ac + 1);
            f.sock = Socket::CreateSocket(stas.Get(i), PacketSocketFactory::GetTypeId());
            f.sock->Bind(remote);
            f.sock->Connect(remote);
            f.sock->SetPriority(AC_UP[ac]);

            double start = g_trafficStart + 0.1 * Uniform01();
            if (g_traffic == "sat")
            {
                Simulator::Schedule(Seconds(start), &SatKick, idx);
            }
            else if (g_traffic == "poisson" || g_traffic == "mmpp")
            {
                f.on = Uniform01() < g_mmppOn / (g_mmppOn + g_mmppOff);
                f.stateEnd = start + Exp(f.on ? g_mmppOn : g_mmppOff);
                Simulator::Schedule(Seconds(start), &StochasticArrival, idx);
            }
            else if (ac == VO)
            {
                f.on = Uniform01() < VO_ON / (VO_ON + VO_OFF);
                f.stateEnd = start + Exp(f.on ? VO_ON : VO_OFF);
                Simulator::Schedule(Seconds(start), &VoiceTick, idx);
            }
            else if (ac == VI)
            {
                Simulator::Schedule(Seconds(start), &VideoFrame, idx, 0u, start);
            }
            else if (ac == BE)
            {
                f.on = Uniform01() < g_webOnMean / (g_webOnMean + g_webOffMean);
                f.stateEnd = start + (f.on ? ParetoPeriod(g_webAlpha, g_webOnMean)
                                           : ParetoPeriod(g_webAlpha, g_webOffMean));
                Simulator::Schedule(Seconds(start), &WebArrival, idx);
            }
            else
            {
                Simulator::Schedule(Seconds(start), &BackupTick, idx);
            }
        }
        auto wmac = DynamicCast<WifiNetDevice>(staDevs.Get(i))->GetMac();
        wmac->TraceConnectWithoutContext("AckedMpdu", MakeBoundCallback(&OnAcked, i));
        wmac->TraceConnectWithoutContext("DroppedMpdu", MakeBoundCallback(&OnDropped, i));
        wmac->TraceConnectWithoutContext("Assoc", MakeCallback(&OnAssoc));
    }
    DynamicCast<WifiNetDevice>(apDev.Get(0))
        ->GetPhy()
        ->GetState()
        ->TraceConnectWithoutContext("State", MakeCallback(&OnPhyState));

    if (g_ctl.enabled)
    {
        if (!ctlCsv.empty())
        {
            g_ctlCsv.open(ctlCsv);
            g_ctlCsv << "t,busy,est,mode,n\n";
        }
        Simulator::Schedule(Seconds(g_trafficStart + g_ctl.period), &ControllerTick);
    }

    // the window closes at simTime; the drain lets queued packets arrive or expire (500 ms)
    Simulator::Stop(Seconds(g_simTime + 0.6));
    Simulator::Run();

    double dur = g_simTime - g_warmup;
    double totalGp = 0;
    std::ostringstream hdr;
    std::ostringstream row;
    hdr << "tag,traffic,fixed,profile,n,seed,edca";
    row << tag << "," << g_traffic << "," << g_fixedSize << "," << g_nProfile << "," << g_nSta
        << "," << seed << ",\"" << edca << "\"";
    for (int ac = 0; ac < 4; ++ac)
    {
        AcStats& s = g_st[ac];
        double off = s.offBytes * 8.0 / dur / 1e6;
        double gp = s.rxBytes * 8.0 / dur / 1e6;
        totalGp += gp;
        double loss = s.offPkts ? 1.0 - double(s.rxPkts) / s.offPkts : 0.0;
        double mean = 0;
        for (double d : s.delays)
        {
            mean += d;
        }
        mean = s.delays.empty() ? 0.0 : mean / s.delays.size();
        double acc = 0;
        for (double d : s.access)
        {
            acc += d;
        }
        double accMean = s.access.empty() ? 0.0 : acc / s.access.size();
        double accP95 = Percentile(s.access, 0.95);
        double p95 = Percentile(s.delays, 0.95);
        double p99 = Percentile(s.delays, 0.99);
        double lost = s.offPkts > s.rxPkts ? double(s.offPkts - s.rxPkts) : 0.0;
        double viol = s.offPkts ? (s.late + lost) / s.offPkts : 0.0;
        std::string a = AC_NAME[ac];
        hdr << "," << a << "_off," << a << "_gp," << a << "_loss," << a << "_mean_ms," << a
            << "_p95_ms," << a << "_p99_ms," << a << "_viol," << a << "_acc_ms," << a
            << "_acc_p95_ms," << a << "_drop_retry," << a << "_drop_queue," << a << "_pkt_B";
        row << "," << off << "," << gp << "," << loss << "," << mean * 1e3 << "," << p95 * 1e3
            << "," << p99 * 1e3 << "," << viol << "," << accMean * 1e3 << "," << accP95 * 1e3
            << "," << s.dropRetry << "," << s.dropQueue << ","
            << (s.offPkts ? double(s.offBytes) / s.offPkts : 0.0);
    }
    uint64_t frames = 0;
    uint64_t onTime = 0;
    for (auto& [k, r] : g_viMsgs)
    {
        frames++;
        if (r.nRx == r.nPkts && r.maxDelay * 1e3 <= g_budgetMs[VI])
        {
            onTime++;
        }
    }
    double busy = 0;
    for (size_t i = 0; i < g_bins.size(); ++i)
    {
        double t = i * g_binS;
        if (t >= g_warmup && t < g_simTime)
        {
            busy += g_bins[i].busy;
        }
    }
    hdr << ",VI_frames,VI_frame_ontime,total_gp,busy_frac,ctl_switches,associated";
    row << "," << frames << "," << (frames ? double(onTime) / frames : 0.0) << "," << totalGp
        << "," << busy / dur << "," << g_ctl.switches << "," << g_assoc;
    std::cout << hdr.str() << "\n" << row.str() << std::endl;

    if (!tsCsv.empty())
    {
        std::ofstream ts(tsCsv);
        ts << "t,n,busy";
        for (int ac = 0; ac < 4; ++ac)
        {
            ts << "," << AC_NAME[ac] << "_sent," << AC_NAME[ac] << "_rx," << AC_NAME[ac]
               << "_mean_ms," << AC_NAME[ac] << "_late";
        }
        ts << ",r\n";
        for (size_t i = 0; i < g_bins.size(); ++i)
        {
            double t = i * g_binS;
            Bin& b = g_bins[i];
            ts << t << "," << ActiveStations(t + 0.5 * g_binS) << "," << b.busy / g_binS;
            for (int ac = 0; ac < 4; ++ac)
            {
                ts << "," << b.sent[ac] << "," << b.rx[ac] << ","
                   << (b.rx[ac] ? b.sumDelay[ac] / b.rx[ac] * 1e3 : 0.0) << "," << b.late[ac];
            }
            ts << "," << RateFactor(t + 0.5 * g_binS) << "\n";
        }
    }

    Simulator::Destroy();
    return 0;
}
