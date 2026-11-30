# SPDX-FileCopyrightText: © 2024 Tiny Tapeout
# SPDX-License-Identifier: Apache-2.0
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles

# uio_in bit layout: [2:0]=CH, [4:3]=REG, [5]=WR, [6]=EN
REG_LO, REG_HI, REG_PRE = 0, 1, 2


async def write_reg(dut, reg, ch, data, en=0):
    base = (en << 6) | (reg << 3) | ch
    dut.ui_in.value = data
    dut.uio_in.value = base           # WR low
    await ClockCycles(dut.clk, 5)
    dut.uio_in.value = base | (1 << 5)  # WR high
    await ClockCycles(dut.clk, 5)
    dut.uio_in.value = base           # WR low
    await ClockCycles(dut.clk, 5)


@cocotb.test()
async def test_pwm_duty(dut):
    cocotb.start_soon(Clock(dut.clk, 10, unit="us").start())

    dut.ena.value = 1
    dut.ui_in.value = 0
    dut.uio_in.value = 0
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, 10)
    dut.rst_n.value = 1
    await ClockCycles(dut.clk, 2)

    # Prescaler 0, and a distinct duty per channel (written before EN)
    await write_reg(dut, REG_PRE, 0, 0)
    duties = [0, 64, 128, 256, 512, 768, 900, 1000]
    for ch, d in enumerate(duties):
        await write_reg(dut, REG_LO, ch, d & 0xFF)
        await write_reg(dut, REG_HI, ch, d >> 8)

    # Enable and count high clocks over exactly one full period
    dut.uio_in.value = 1 << 6
    period = 8 * 1 * 1024
    await ClockCycles(dut.clk, 8 * 2)   # let outputs settle
    highs = [0] * 8
    for _ in range(period):
        await ClockCycles(dut.clk, 1)
        v = int(dut.uo_out.value)
        for ch in range(8):
            highs[ch] += (v >> ch) & 1

    for ch, d in enumerate(duties):
        expected = 8 * d
        dut._log.info(f"ch{ch}: duty={d} high={highs[ch]} expected={expected}")
        assert abs(highs[ch] - expected) <= 16, f"channel {ch} mismatch"
