"""第 19 课（可选）：把同一段代码放到托管沙箱服务 Floo 上跑，和手写的进程级沙箱对照。

    pip install floo-sandbox                                 # 可选依赖，课程离线测试不需要它
    FLOO_API_KEY=... .venv/bin/python lessons/19_mcp_and_sandbox/floo_compare.py

和 sdk_compare.py 一样：没装可选依赖、或没设置 API key 时只打印一行跳过说明并返回 False，
不影响离线测试。区别在隔离边界：sandbox.py 的代码以你的用户身份在本机子进程里运行，
读得到 ~/.ssh、也禁不了网络；这里的代码运行在服务商的 microVM 里，碰不到你的机器。
代价也正是 1.9 节说的那一条：代码和数据要交给第三方，按量付费。
"""

from __future__ import annotations

import asyncio
import importlib.util
import os


def floo_available() -> bool:
    return importlib.util.find_spec("floo_sandbox") is not None and bool(os.environ.get("FLOO_API_KEY"))


def run_on_floo(code: str, timeout_s: int = 60) -> tuple[int, str, str]:
    """在 Floo 沙箱里执行 code，返回 (exit_code, stdout, stderr)。同步阻塞，调用方放进线程。

    block_network=True 对应本课的原则「默认没有网络」；env 不传任何变量，
    对应「沙箱里没有密钥」——FLOO_API_KEY 只留在本机进程里，不进沙箱。
    """
    import floo_sandbox

    app = floo_sandbox.App.lookup("hello-agent-system", create_if_missing=True)
    sandbox = floo_sandbox.Sandbox.create(
        app=app,
        image=floo_sandbox.Image.debian_slim(),
        timeout=timeout_s,
        block_network=True,
    )
    try:
        sandbox.filesystem.write_text(code, "/tmp/main.py")
        process = sandbox.exec("python3", "/tmp/main.py", timeout=timeout_s)
        stdout = process.stdout.read()
        stderr = process.stderr.read()
        return process.wait(), stdout, stderr
    finally:
        sandbox.terminate()  # 一次性环境，用完即焚，和 sandbox.py 的临时目录同一个意思


async def run_comparison(out=print) -> bool:
    """跑一段和 demo 相同的代码。没装 floo-sandbox 或没设置 FLOO_API_KEY 时返回 False。"""
    if importlib.util.find_spec("floo_sandbox") is None:
        out("  （没有安装 floo-sandbox，跳过。想看对照：pip install floo-sandbox）")
        return False
    if not os.environ.get("FLOO_API_KEY"):
        out("  （没有设置 FLOO_API_KEY，跳过。Floo 是托管服务，需要一个 API key 才能创建沙箱）")
        return False
    # SDK 的同步调用会阻塞等待网络；按第 6 节坑 13 的做法放进线程，不卡事件循环。
    exit_code, stdout, stderr = await asyncio.to_thread(
        run_on_floo, "print(sum(range(10)))"
    )
    out(f"  [Floo] exit_code={exit_code}，stdout={stdout.strip()!r}，stderr={stderr.strip()!r}")
    out("         同一段代码在 sandbox.py 里以你的用户身份运行；在这里它运行在服务商的 microVM 里。")
    return True


if __name__ == "__main__":
    asyncio.run(run_comparison())
