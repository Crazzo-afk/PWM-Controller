import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles

REG_LO, REG_HI, REG_PRE = 0, 1, 2

async def write_reg(dut, reg, ch, data, en=0):
    base = (en << 6) | (reg << 3) | ch
    dut.ui_in.value = data
    dut.uio_in.value = base
    await ClockCycles(dut.clk, 5)
    dut.uio_in.value = base | (1 << 5)
    await ClockCycles(dut.clk, 5)
    dut.uio_in.value = base
    await ClockCycles(dut.clk, 5)

async def reset(dut):
    cocotb.start_soon(Clock(dut.clk, 10, unit="us").start())
    dut.ena.value = 1; dut.ui_in.value = 0; dut.uio_in.value = 0; dut.rst_n.value = 0
    await ClockCycles(dut.clk, 10)
    dut.rst_n.value = 1
    await ClockCycles(dut.clk, 2)

async def measure(dut, period):
    highs = [0]*8
    for _ in range(period):
        await ClockCycles(dut.clk, 1)
        v = int(dut.uo_out.value)
        for ch in range(8): highs[ch] += (v >> ch) & 1
    return highs

@cocotb.test()
async def test_pwm_duty(dut):   # original test, unchanged
    await reset(dut)
    await write_reg(dut, REG_PRE, 0, 0)
    duties = [0, 64, 128, 256, 512, 768, 900, 1000]
    for ch, d in enumerate(duties):
        await write_reg(dut, REG_LO, ch, d & 0xFF)
        await write_reg(dut, REG_HI, ch, d >> 8)
    dut.uio_in.value = 1 << 6
    await ClockCycles(dut.clk, 16)
    highs = await measure(dut, 8*1024)
    for ch, d in enumerate(duties):
        assert abs(highs[ch] - 8*d) <= 16, f"ch{ch}"

@cocotb.test()
async def test_reset_state(dut):
    await reset(dut)
    assert int(dut.uio_oe.value) == 0x80
    dut.uio_in.value = 1 << 6            # enable with NO writes
    for _ in range(3000):
        await ClockCycles(dut.clk, 1)
        assert int(dut.uo_out.value) == 0   # raises on X as well

@cocotb.test()
async def test_prescaler_8bit(dut):
    await reset(dut)
    P = 17                                  # needs bit 4
    await write_reg(dut, REG_PRE, 0, P)
    await write_reg(dut, REG_LO, 0, 128)
    await write_reg(dut, REG_HI, 0, 0)
    for ch in range(1, 8):
        await write_reg(dut, REG_LO, ch, 0); await write_reg(dut, REG_HI, ch, 0)
    dut.uio_in.value = 1 << 6
    await ClockCycles(dut.clk, 16)
    highs = await measure(dut, 8*1024*(P+1))
    assert abs(highs[0] - 8*128*(P+1)) <= 16*(P+1), highs[0]

@cocotb.test()
async def test_disable_and_period_pulse(dut):
    await reset(dut)
    await write_reg(dut, REG_PRE, 0, 0)
    for ch in range(8):
        await write_reg(dut, REG_LO, ch, 255); await write_reg(dut, REG_HI, ch, 3)
    dut.uio_in.value = 1 << 6
    pulses = 0
    for _ in range(8192*2 + 100):
        await ClockCycles(dut.clk, 1)
        pulses += (int(dut.uio_out.value) >> 7) & 1
    assert pulses == 2, pulses
    dut.uio_in.value = 0                    # disable
    await ClockCycles(dut.clk, 10)
    assert int(dut.uo_out.value) == 0
