// Interactive & Batch Verilator RTL Runner for ps4_bitserial_top
// Drives the real synthesized Verilog RTL (all 5 PL modules) over AXI4-Stream & AXI4-Lite.
// Modes:
//   --batch <N> --vec-dir <dir>   : Verify N samples (1..2947) in both 8b and 4b modes, emit JSON
//   --daemon                      : Line-oriented stdin/stdout server for sub-5ms live RTL inference

#include <chrono>
#include <cstdint>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

#include "Vps4_bitserial_top.h"
#include "verilated.h"

double sc_time_stamp() { return 0.0; }

static std::vector<uint8_t> load_hex_vec(const std::string &path) {
    std::ifstream ifs(path);
    if (!ifs) {
        std::cerr << "ERROR: cannot open " << path << std::endl;
        std::exit(2);
    }
    std::vector<uint8_t> out;
    std::string tok;
    while (ifs >> tok) {
        out.push_back(static_cast<uint8_t>(std::stoul(tok, nullptr, 16)));
    }
    return out;
}

static inline void tick(Vps4_bitserial_top *dut) {
    dut->clk = 0;
    dut->eval();
    dut->clk = 1;
    dut->eval();
}

static void axi_write(Vps4_bitserial_top *dut, uint8_t addr, uint32_t data) {
    dut->s_axi_awaddr  = addr;
    dut->s_axi_awvalid = 1;
    dut->s_axi_wdata   = data;
    dut->s_axi_wstrb   = 0xF;
    dut->s_axi_wvalid  = 1;
    dut->s_axi_bready  = 1;
    bool aw_done = false, w_done = false;
    for (int g = 0; (!aw_done || !w_done) && g < 1000; ++g) {
        dut->clk = 0;
        dut->eval();
        bool aw_hs = dut->s_axi_awvalid && dut->s_axi_awready;
        bool w_hs  = dut->s_axi_wvalid && dut->s_axi_wready;
        dut->clk = 1;
        dut->eval();
        if (aw_hs) { dut->s_axi_awvalid = 0; aw_done = true; }
        if (w_hs)  { dut->s_axi_wvalid = 0;  w_done = true; }
    }
    for (int g = 0; g < 1000; ++g) {
        dut->clk = 0;
        dut->eval();
        bool b_hs = dut->s_axi_bvalid;
        dut->clk = 1;
        dut->eval();
        if (b_hs) { dut->s_axi_bready = 0; return; }
    }
}

static uint32_t axi_read(Vps4_bitserial_top *dut, uint8_t addr) {
    dut->s_axi_araddr  = addr;
    dut->s_axi_arvalid = 1;
    dut->s_axi_rready  = 1;
    for (int g = 0; g < 1000; ++g) {
        dut->clk = 0;
        dut->eval();
        bool ar_hs = dut->s_axi_arvalid && dut->s_axi_arready;
        dut->clk = 1;
        dut->eval();
        if (ar_hs) { dut->s_axi_arvalid = 0; break; }
    }
    for (int g = 0; g < 1000; ++g) {
        dut->clk = 0;
        dut->eval();
        bool r_hs = dut->s_axi_rvalid;
        uint32_t val = dut->s_axi_rdata;
        dut->clk = 1;
        dut->eval();
        if (r_hs) { dut->s_axi_rready = 0; return val; }
    }
    return 0;
}

struct RtlResult {
    int pred_class;
    int max_logit;
    uint32_t cycles;
    uint32_t status_reg;
    uint32_t pred_reg;
    uint32_t config_meta;
    uint32_t cyc_4b_last;
    uint32_t cyc_8b_last;
    uint32_t total_count;
    uint32_t correct_count;
    uint32_t leds;
    int rx_cycles;
};

static RtlResult run_one_rtl(Vps4_bitserial_top *dut, const uint8_t *vec561, int mode_8b, int y_true) {
    dut->sw0 = mode_8b ? 1 : 0;
    for (int i = 0; i < 3; ++i) tick(dut);

    // Latch expected label & clear done_sticky; keep sw_override_en=0 so physical SW0 path is exercised
    axi_write(dut, 0x00, (1U << 7) | ((static_cast<uint32_t>(y_true) & 0x7U) << 4));

    int rx_cycs = 0;
    for (int beat = 0; beat < 141; ++beat) {
        int k = beat * 4;
        uint32_t word = 0;
        if (beat < 140) {
            word = (static_cast<uint32_t>(vec561[k + 3]) << 24) |
                   (static_cast<uint32_t>(vec561[k + 2]) << 16) |
                   (static_cast<uint32_t>(vec561[k + 1]) << 8)  |
                   static_cast<uint32_t>(vec561[k + 0]);
        } else {
            word = static_cast<uint32_t>(vec561[560]);
        }
        dut->s_axis_tdata  = word;
        dut->s_axis_tvalid = 1;
        dut->s_axis_tlast  = (beat == 140) ? 1 : 0;

        for (int g = 0; g < 1000; ++g) {
            dut->clk = 0;
            dut->eval();
            bool hs = (dut->s_axis_tready != 0);
            dut->clk = 1;
            dut->eval();
            rx_cycs++;
            if (hs) break;
        }
        dut->s_axis_tvalid = 0;
        dut->s_axis_tlast  = 0;
    }

    int min_wait = mode_8b ? 18540 : 9308;
    for (int w = 0; w < min_wait; ++w) tick(dut);

    uint32_t status = 0;
    for (int g = 0; g < 500; ++g) {
        status = axi_read(dut, 0x04);
        if (status & 0x02U) break;
        tick(dut);
    }

    uint32_t pred_reg = axi_read(dut, 0x08);
    uint32_t cyc_reg  = axi_read(dut, 0x0C);
    uint32_t tot_reg  = axi_read(dut, 0x10);
    uint32_t cor_reg  = axi_read(dut, 0x14);
    uint32_t c4_reg   = axi_read(dut, 0x18);
    uint32_t c8_reg   = axi_read(dut, 0x1C);
    uint32_t cfg_reg  = axi_read(dut, 0x20);

    int8_t signed_logit = static_cast<int8_t>((pred_reg >> 8) & 0xFFU);

    RtlResult res{};
    res.pred_class    = static_cast<int>(pred_reg & 0x7U);
    res.max_logit     = static_cast<int>(signed_logit);
    res.cycles        = cyc_reg;
    res.status_reg    = status;
    res.pred_reg      = pred_reg;
    res.config_meta   = cfg_reg;
    res.cyc_4b_last   = c4_reg;
    res.cyc_8b_last   = c8_reg;
    res.total_count   = tot_reg;
    res.correct_count = cor_reg;
    res.leds          = static_cast<uint32_t>(dut->leds);
    res.rx_cycles     = rx_cycs;
    return res;
}

static void reset_dut(Vps4_bitserial_top *dut) {
    dut->rst_n         = 0;
    dut->sw0           = 1;
    dut->s_axis_tdata  = 0;
    dut->s_axis_tvalid = 0;
    dut->s_axis_tlast  = 0;
    dut->s_axi_awaddr  = 0;
    dut->s_axi_awvalid = 0;
    dut->s_axi_wdata   = 0;
    dut->s_axi_wstrb   = 0;
    dut->s_axi_wvalid  = 0;
    dut->s_axi_bready  = 0;
    dut->s_axi_araddr  = 0;
    dut->s_axi_arvalid = 0;
    dut->s_axi_rready  = 0;
    for (int i = 0; i < 6; ++i) tick(dut);
    dut->rst_n = 1;
    for (int i = 0; i < 3; ++i) tick(dut);
}

static int run_daemon(Vps4_bitserial_top *dut) {
    std::string line;
    while (std::getline(std::cin, line)) {
        if (line.empty()) continue;
        std::istringstream iss(line);
        std::string cmd;
        iss >> cmd;
        if (cmd == "QUIT") break;
        if (cmd == "RESET") {
            axi_write(dut, 0x00, 0x08);
            std::cout << "{\"ok\":true}" << std::endl;
            continue;
        }
        if (cmd != "INFER") {
            std::cout << "{\"error\":\"unknown command\"}" << std::endl;
            continue;
        }
        int mode_8b = 1, y_true = 0;
        iss >> mode_8b >> y_true;
        std::vector<uint8_t> vec(561, 0);
        for (int i = 0; i < 561; ++i) {
            int val = 0;
            if (!(iss >> val)) break;
            vec[i] = static_cast<uint8_t>(static_cast<int8_t>(val));
        }
        auto t0 = std::chrono::steady_clock::now();
        RtlResult r = run_one_rtl(dut, vec.data(), mode_8b, y_true);
        auto t1 = std::chrono::steady_clock::now();
        double wall_ms = std::chrono::duration<double, std::milli>(t1 - t0).count();

        std::cout << "{"
                  << "\"pred_class\":" << r.pred_class << ","
                  << "\"max_logit\":" << r.max_logit << ","
                  << "\"cycles\":" << r.cycles << ","
                  << "\"rx_cycles\":" << r.rx_cycles << ","
                  << "\"status_reg\":" << r.status_reg << ","
                  << "\"pred_reg\":" << r.pred_reg << ","
                  << "\"config_meta\":" << r.config_meta << ","
                  << "\"cyc_4b_last\":" << r.cyc_4b_last << ","
                  << "\"cyc_8b_last\":" << r.cyc_8b_last << ","
                  << "\"total_count\":" << r.total_count << ","
                  << "\"correct_count\":" << r.correct_count << ","
                  << "\"leds\":" << r.leds << ","
                  << "\"dsp0\":" << ((r.status_reg >> 4) & 1U) << ","
                  << "\"wall_ms\":" << wall_ms
                  << "}" << std::endl;
    }
    return 0;
}

static int run_batch_mode(Vps4_bitserial_top *dut, int n_samples) {
    const int N_ALL = 2947;
    const int N_IN1 = 561;
    if (n_samples <= 0 || n_samples > N_ALL) n_samples = N_ALL;

    auto x8    = load_hex_vec("test_x_8b_all.mem");
    auto x4    = load_hex_vec("test_x_4b_all.mem");
    auto p8    = load_hex_vec("test_pred_8b_all.mem");
    auto p4    = load_hex_vec("test_pred_4b_all.mem");
    auto ytrue = load_hex_vec("test_y_true_all.mem");

    auto t0 = std::chrono::steady_clock::now();
    int cor8 = 0, cor4 = 0, mis8 = 0, mis4 = 0;
    uint32_t cyc8 = 0, cyc4 = 0;
    int cm8[6][6] = {{0}};
    int cm4[6][6] = {{0}};
    int per_tot[6] = {0};
    int per_c8[6] = {0};
    int per_c4[6] = {0};

    axi_write(dut, 0x00, 0x08);
    for (int s = 0; s < n_samples; ++s) {
        int yt = ytrue[s];
        per_tot[yt]++;

        RtlResult r8 = run_one_rtl(dut, &x8[s * N_IN1], 1, yt);
        cyc8 = r8.cycles;
        if (r8.pred_class != p8[s]) mis8++;
        if (r8.pred_class == yt) { cor8++; per_c8[yt]++; }
        cm8[yt][r8.pred_class]++;

        RtlResult r4 = run_one_rtl(dut, &x4[s * N_IN1], 0, yt);
        cyc4 = r4.cycles;
        if (r4.pred_class != p4[s]) mis4++;
        if (r4.pred_class == yt) { cor4++; per_c4[yt]++; }
        cm4[yt][r4.pred_class]++;
    }
    auto t1 = std::chrono::steady_clock::now();
    double wall_ms = std::chrono::duration<double, std::milli>(t1 - t0).count();

    std::cout << "{"
              << "\"n_samples\":" << n_samples << ","
              << "\"wall_ms\":" << wall_ms << ","
              << "\"mode8\":{\"correct\":" << cor8 << ",\"mismatches\":" << mis8
              << ",\"cycles\":" << cyc8 << ",\"acc_pct\":" << (100.0 * cor8 / n_samples) << "},"
              << "\"mode4\":{\"correct\":" << cor4 << ",\"mismatches\":" << mis4
              << ",\"cycles\":" << cyc4 << ",\"acc_pct\":" << (100.0 * cor4 / n_samples) << "},"
              << "\"speedup\":" << (static_cast<double>(cyc8) / cyc4) << ","
              << "\"dsp0\":1,\"cm8\":[";
    for (int r = 0; r < 6; ++r) {
        std::cout << "[";
        for (int c = 0; c < 6; ++c) std::cout << cm8[r][c] << (c < 5 ? "," : "");
        std::cout << "]" << (r < 5 ? "," : "");
    }
    std::cout << "],\"cm4\":[";
    for (int r = 0; r < 6; ++r) {
        std::cout << "[";
        for (int c = 0; c < 6; ++c) std::cout << cm4[r][c] << (c < 5 ? "," : "");
        std::cout << "]" << (r < 5 ? "," : "");
    }
    std::cout << "],\"per_class\":[";
    for (int c = 0; c < 6; ++c) {
        std::cout << "{\"tot\":" << per_tot[c] << ",\"c8\":" << per_c8[c] << ",\"c4\":" << per_c4[c] << "}"
                  << (c < 5 ? "," : "");
    }
    std::cout << "]}" << std::endl;
    return (mis8 == 0 && mis4 == 0) ? 0 : 1;
}

int main(int argc, char **argv) {
    Verilated::commandArgs(argc, argv);
    bool daemon = false;
    int batch_n = 0;
    for (int i = 1; i < argc; ++i) {
        std::string a = argv[i];
        if (a == "--daemon") daemon = true;
        else if (a == "--batch" && i + 1 < argc) batch_n = std::atoi(argv[++i]);
    }

    Vps4_bitserial_top *dut = new Vps4_bitserial_top;
    reset_dut(dut);

    int rc = 0;
    if (daemon) rc = run_daemon(dut);
    else        rc = run_batch_mode(dut, batch_n > 0 ? batch_n : 100);

    delete dut;
    return rc;
}
