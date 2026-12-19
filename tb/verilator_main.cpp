// Verilator C++ Full-System Verification Harness for ps4_bitserial_top
// Verifies ALL 2,947 UCI HAR test vectors bit-exact against Python golden reference
// in BOTH 8-bit mode (SW0=1) and 4-bit mode (SW0=0), including AXI-Stream stalls & AXI4-Lite checks.

#include <cstdint>
#include <cstdlib>
#include <fstream>
#include <iomanip>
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

static void tick(Vps4_bitserial_top *dut) {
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
        bool w_hs  = dut->s_axi_wvalid  && dut->s_axi_wready;
        dut->clk = 1;
        dut->eval();
        if (aw_hs) {
            dut->s_axi_awvalid = 0;
            aw_done = true;
        }
        if (w_hs) {
            dut->s_axi_wvalid = 0;
            w_done = true;
        }
    }
    if (!aw_done || !w_done) {
        std::cerr << "FAIL: axi_write AW/W timeout addr=" << int(addr) << std::endl;
        std::exit(1);
    }
    for (int g = 0; g < 1000; ++g) {
        dut->clk = 0;
        dut->eval();
        bool b_hs = dut->s_axi_bvalid;
        dut->clk = 1;
        dut->eval();
        if (b_hs) {
            dut->s_axi_bready = 0;
            return;
        }
    }
    std::cerr << "FAIL: axi_write BVALID timeout addr=" << int(addr) << std::endl;
    std::exit(1);
}

static uint32_t axi_read(Vps4_bitserial_top *dut, uint8_t addr) {
    dut->s_axi_araddr  = addr;
    dut->s_axi_arvalid = 1;
    dut->s_axi_rready  = 1;
    bool ar_done = false;
    for (int g = 0; !ar_done && g < 1000; ++g) {
        dut->clk = 0;
        dut->eval();
        bool ar_hs = dut->s_axi_arvalid && dut->s_axi_arready;
        dut->clk = 1;
        dut->eval();
        if (ar_hs) {
            dut->s_axi_arvalid = 0;
            ar_done = true;
        }
    }
    if (!ar_done) {
        std::cerr << "FAIL: axi_read ARREADY timeout addr=" << int(addr) << std::endl;
        std::exit(1);
    }
    for (int g = 0; g < 1000; ++g) {
        dut->clk = 0;
        dut->eval();
        bool r_hs = dut->s_axi_rvalid;
        uint32_t val = dut->s_axi_rdata;
        dut->clk = 1;
        dut->eval();
        if (r_hs) {
            dut->s_axi_rready = 0;
            return val;
        }
    }
    std::cerr << "FAIL: axi_read RVALID timeout addr=" << int(addr) << std::endl;
    std::exit(1);
}

int main(int argc, char **argv) {
    Verilated::commandArgs(argc, argv);

    const int N_ALL = 2947;
    const int N_IN1 = 561;

    auto x8    = load_hex_vec("test_x_8b_all.mem");
    auto x4    = load_hex_vec("test_x_4b_all.mem");
    auto p8    = load_hex_vec("test_pred_8b_all.mem");
    auto p4    = load_hex_vec("test_pred_4b_all.mem");
    auto ytrue = load_hex_vec("test_y_true_all.mem");

    if (static_cast<int>(x8.size()) != N_ALL * N_IN1 ||
        static_cast<int>(x4.size()) != N_ALL * N_IN1 ||
        static_cast<int>(p8.size()) != N_ALL ||
        static_cast<int>(p4.size()) != N_ALL ||
        static_cast<int>(ytrue.size()) != N_ALL) {
        std::cerr << "ERROR: unexpected vector file sizes!" << std::endl;
        return 2;
    }

    Vps4_bitserial_top *dut = new Vps4_bitserial_top;
    dut->rst_n = 0;
    dut->sw0 = 1;
    dut->s_axis_tdata = 0;
    dut->s_axis_tvalid = 0;
    dut->s_axis_tlast = 0;
    dut->s_axi_awaddr = 0;
    dut->s_axi_awvalid = 0;
    dut->s_axi_wdata = 0;
    dut->s_axi_wstrb = 0;
    dut->s_axi_wvalid = 0;
    dut->s_axi_bready = 0;
    dut->s_axi_araddr = 0;
    dut->s_axi_arvalid = 0;
    dut->s_axi_rready = 0;

    for (int i = 0; i < 6; ++i) tick(dut);
    dut->rst_n = 1;
    for (int i = 0; i < 3; ++i) tick(dut);

    int err_cnt = 0;
    int correct_8b = 0, correct_4b = 0;
    uint32_t cyc_8b = 0, cyc_4b = 0;

    for (int mode = 1; mode >= 0; --mode) {
        dut->sw0 = mode;
        for (int i = 0; i < 4; ++i) tick(dut); // settle 2-FF SW0 synchronizer

        for (int s = 0; s < N_ALL; ++s) {
            const uint8_t *vec = (mode == 1) ? &x8[s * N_IN1] : &x4[s * N_IN1];
            uint8_t gold_pred  = (mode == 1) ? p8[s] : p4[s];
            uint8_t yt         = ytrue[s];

            if (s < 30 || s == N_ALL - 1) {
                axi_write(dut, 0x00, (1U << 7) | ((yt & 0x7U) << 4));
            }

            // Stream 141 32-bit AXI-Stream beats
            for (int beat = 0; beat < 141; ++beat) {
                int k = beat * 4;
                uint32_t word = 0;
                if (beat < 140) {
                    word = (static_cast<uint32_t>(vec[k + 3]) << 24) |
                           (static_cast<uint32_t>(vec[k + 2]) << 16) |
                           (static_cast<uint32_t>(vec[k + 1]) << 8)  |
                           static_cast<uint32_t>(vec[k + 0]);
                } else {
                    word = static_cast<uint32_t>(vec[560]);
                }

                // Inject TVALID stalls on first 30 samples
                if (s < 30 && (beat % 11) == 3) {
                    dut->s_axis_tvalid = 0;
                    tick(dut);
                }

                dut->s_axis_tdata  = word;
                dut->s_axis_tvalid = 1;
                dut->s_axis_tlast  = (beat == 140) ? 1 : 0;

                bool axis_hs = false;
                for (int g = 0; g < 1000; ++g) {
                    dut->clk = 0;
                    dut->eval();
                    axis_hs = (dut->s_axis_tready != 0);
                    dut->clk = 1;
                    dut->eval();
                    if (axis_hs) break;
                }
                if (!axis_hs) {
                    std::cerr << "FAIL: AXIS TREADY timeout mode=" << mode << " s=" << s << " beat=" << beat << std::endl;
                    return 1;
                }

                dut->s_axis_tvalid = 0;
                dut->s_axis_tlast  = 0;
            }
            if ((s % 500) == 0 || s == N_ALL - 1) {
                std::cerr << "[verilator] mode=" << (mode ? "8b" : "4b")
                          << " sample " << (s + 1) << "/" << N_ALL << std::endl;
            }

            // Poll AXI4-Lite STATUS or wait until done_sticky (bit 1) rises
            // Wait deterministic cycles or check via fast AXI read once busy drops
            int guard = 0;
            uint32_t status = 0;
            // First wait minimum compute cycles without polling overhead
            int min_wait = (mode == 1) ? 18540 : 9308;
            for (int w = 0; w < min_wait; ++w) tick(dut);

            while (guard < 500) {
                status = axi_read(dut, 0x04);
                if (status & 0x02U) break;
                tick(dut);
                guard++;
            }
            if (!(status & 0x02U)) {
                std::cerr << "FAIL: timeout waiting for done_sticky mode=" << mode << " s=" << s << std::endl;
                return 1;
            }

            uint32_t pred_reg = axi_read(dut, 0x08);
            uint32_t cyc_reg  = axi_read(dut, 0x0C);
            uint8_t got_pred  = static_cast<uint8_t>(pred_reg & 0x7U);

            if (mode == 1) cyc_8b = cyc_reg;
            else           cyc_4b = cyc_reg;

            if (got_pred != gold_pred) {
                std::cerr << "FAIL [mode=" << mode << " s=" << s << "] got=" << int(got_pred)
                          << " exp=" << int(gold_pred) << std::endl;
                err_cnt++;
                if (err_cnt > 20) break;
            }
            if (s < 30 || s == N_ALL - 1) {
                if (((status >> 4) & 1U) != 1U || ((dut->leds >> 7) & 1U) != 1U || (dut->leds & 7U) != got_pred) {
                    std::cerr << "FAIL [status/leds] mode=" << mode << " s=" << s
                              << " status=0x" << std::hex << status << " leds=" << int(dut->leds) << std::dec << std::endl;
                    err_cnt++;
                }
            }
            if (got_pred == yt) {
                if (mode == 1) correct_8b++;
                else           correct_4b++;
            }

            // Clear done_sticky by writing CTRL (preserve expected_valid=0)
            axi_write(dut, 0x00, 0x00);
        }
    }

    uint32_t c4_reg = axi_read(dut, 0x18);
    uint32_t c8_reg = axi_read(dut, 0x1C);
    if (c4_reg != cyc_4b || c8_reg != cyc_8b) {
        std::cerr << "FAIL [4b/8b cycle regs] got=(" << c4_reg << "," << c8_reg << ") exp=(" << cyc_4b << "," << cyc_8b << ")" << std::endl;
        err_cnt++;
    }

    delete dut;
    if (err_cnt != 0) {
        std::cerr << "FAIL: Verilator 2947-sample suite failed with " << err_cnt << " errors" << std::endl;
        return 1;
    }

    std::cout << std::fixed << std::setprecision(2)
              << "PASS: verilator_2947_full (N=" << N_ALL
              << " | 8b acc=" << correct_8b << "/" << N_ALL << " (" << (100.0 * correct_8b / N_ALL) << "%) @ " << cyc_8b << " cyc"
              << " | 4b acc=" << correct_4b << "/" << N_ALL << " (" << (100.0 * correct_4b / N_ALL) << "%) @ " << cyc_4b << " cyc"
              << " | speedup=" << std::setprecision(3) << (double(cyc_8b) / double(cyc_4b)) << "x | 0 mismatches)"
              << std::endl;
    return 0;
}
