# Tensor TFLOPS matmul bench (BF16/FP16 su FP32 acc, TF32, FP32, INT8 su INT32 acc) - prieš/po GPU unlock.
# INT8 (torch._int_mm) = tas pats kelias, kurį naudoja llama.cpp MMQ kvantuotam prefill'ui; rodoma TOPS.
# Naudojimas: python tensor_bench.py <out.json>
import json, sys, time
import torch

N, ITERS = 8192, 50


def bench(dtype, tf32=False):
    torch.backends.cuda.matmul.allow_tf32 = tf32
    torch.backends.cuda.matmul.allow_fp16_reduced_precision_reduction = False
    torch.backends.cuda.matmul.allow_bf16_reduced_precision_reduction = False
    a = torch.randn(N, N, device="cuda", dtype=dtype)
    b = torch.randn(N, N, device="cuda", dtype=dtype)
    for _ in range(5):
        a @ b
    torch.cuda.synchronize()
    t0 = time.perf_counter()
    for _ in range(ITERS):
        a @ b
    torch.cuda.synchronize()
    return round(2 * N ** 3 * ITERS / (time.perf_counter() - t0) / 1e12, 1)


def bench_int8():
    try:
        a = torch.randint(-128, 127, (N, N), device="cuda", dtype=torch.int8)
        b = torch.randint(-128, 127, (N, N), device="cuda", dtype=torch.int8)
        for _ in range(5):
            torch._int_mm(a, b)
        torch.cuda.synchronize()
        t0 = time.perf_counter()
        for _ in range(ITERS):
            torch._int_mm(a, b)
        torch.cuda.synchronize()
        return round(2 * N ** 3 * ITERS / (time.perf_counter() - t0) / 1e12, 1)
    except Exception as e:  # senas torch / nepalaikoma - kiti matavimai lieka
        return f"klaida: {type(e).__name__}: {e}"[:120]


res = {"gpu": torch.cuda.get_device_name(0), "torch": torch.__version__,
       "BF16 (FP32 acc)": bench(torch.bfloat16), "FP16 (FP32 acc)": bench(torch.float16),
       "TF32": bench(torch.float32, tf32=True), "FP32": bench(torch.float32),
       "INT8 (INT32 acc, TOPS)": bench_int8()}
print(json.dumps(res, indent=1))
if len(sys.argv) > 1:
    with open(sys.argv[1], "w") as f:
        json.dump(res, f, indent=1)
