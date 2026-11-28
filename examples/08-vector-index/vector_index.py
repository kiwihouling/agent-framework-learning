"""向量库与索引的最小演示：Flat、IVF、HNSW 三种方式查同一句话。

只依赖 numpy。为了能画图、能手算，演示用的向量只有 2 维，且是手工设定的；
真实场景中向量由 Embedding 模型生成，通常有几百到几千维。
距离使用欧氏距离（L2）；向量归一化后，L2 与余弦相似度的排序结果一致。

运行：
    python vector_index.py           # 12 句话的逐步演示
    python vector_index.py --scale   # 追加规模实验：2 万条 32 维随机向量

讲解见 docs/03-context/vector-db.md。
"""

import heapq
import math
import sys

import numpy as np

sys.stdout.reconfigure(encoding="utf-8")

# ---------------------------------------------------------------------------
# 演示数据：每条记录 = id + 向量 + 原文 + 元数据
# 假设 Embedding 模型把语义映射成二维坐标：左上偏"差旅"，右上偏"IT"，下方偏"人事"。
# 同一主题的句子落在相近的位置。
# ---------------------------------------------------------------------------
RECORDS = [
    # id, 向量,        原文,                              元数据
    (0, (2.0, 8.0), "一线城市普通员工住宿标准 500 元/晚", {"kb": "财务"}),
    (1, (3.0, 9.0), "出差交通优先乘坐高铁二等座", {"kb": "财务"}),
    (2, (1.0, 7.0), "超标部分需部门负责人事先审批", {"kb": "财务"}),
    (3, (3.0, 7.5), "出差补贴每天 100 元", {"kb": "财务"}),
    (4, (8.0, 8.5), "VPN 连不上请先重启客户端", {"kb": "IT"}),
    (5, (7.0, 9.0), "新电脑通过 IT 服务台申请", {"kb": "IT"}),
    (6, (9.0, 7.5), "账号密码每 90 天强制修改", {"kb": "IT"}),
    (7, (8.0, 7.0), "打印机驱动在软件中心下载", {"kb": "IT"}),
    (8, (4.0, 2.0), "年假天数按工龄计算", {"kb": "人事"}),
    (9, (5.0, 1.0), "病假需提供医院证明", {"kb": "人事"}),
    (10, (6.0, 2.5), "婚假为 10 个工作日", {"kb": "人事"}),
    (11, (5.0, 3.0), "加班可在一个月内调休", {"kb": "人事"}),
]
QUERY_TEXT = "出差住酒店一晚能报多少钱"
QUERY_VEC = (2.3, 8.3)  # 假设 Embedding 模型给出的查询向量

# 演示用的 HNSW 层数。真实实现里层数随机生成（越高层节点越少），这里固定下来，保证可复现：
# 节点 6 在第 2 层（入口），节点 1、6、9 在第 1 层，其余只在第 0 层。
DEMO_LEVELS = {i: 0 for i in range(len(RECORDS))}
DEMO_LEVELS.update({1: 1, 9: 1, 6: 2})


def fmt(v):
    return "(" + ", ".join(f"{x:g}" for x in np.round(v, 2)) + ")"


class Counter:
    """统计距离计算次数，用来比较各种索引的工作量。"""

    def __init__(self, vectors):
        self.vectors = vectors
        self.n = 0

    def __call__(self, i, q):
        self.n += 1
        return float(np.linalg.norm(self.vectors[i] - q))


# ---------------------------------------------------------------------------
# Flat：不建索引，和每一条都比
# ---------------------------------------------------------------------------
def flat_search(vectors, q, k):
    ds = np.linalg.norm(vectors - q, axis=1)
    top = np.argsort(ds)[:k]
    return [(float(ds[i]), int(i)) for i in top], len(vectors)


# ---------------------------------------------------------------------------
# IVF：先聚类，每个簇一张"倒排表"；查询时只翻离查询最近的 nprobe 个簇
# ---------------------------------------------------------------------------
class IVF:
    def __init__(self, vectors, n_lists, init_ids=None, iters=10, seed=0):
        self.vectors = vectors
        rng = np.random.default_rng(seed)
        ids = init_ids if init_ids is not None else rng.choice(len(vectors), n_lists, replace=False)
        cen = vectors[list(ids)].copy()
        for _ in range(iters):  # k-means
            assign = np.array([np.argmin(np.linalg.norm(cen - v, axis=1)) for v in vectors])
            cen = np.array([vectors[assign == c].mean(axis=0) if (assign == c).any() else cen[c]
                            for c in range(n_lists)])
        self.centroids = cen
        self.lists = {c: [int(i) for i in np.where(assign == c)[0]] for c in range(n_lists)}

    def search(self, q, k, nprobe, trace=False):
        cnt = Counter(self.vectors)
        cd = sorted((float(np.linalg.norm(c - q)), i) for i, c in enumerate(self.centroids))
        cnt.n += len(self.centroids)
        if trace:
            for d, c in cd:
                print(f"  查询到簇 {c} 中心 {fmt(self.centroids[c])} 的距离 = {d:.3f}")
        probe = [c for _, c in cd[:nprobe]]
        cand = [i for c in probe for i in self.lists[c]]
        if trace:
            print(f"  nprobe={nprobe}，只翻簇 {probe}，候选 id = {cand}")
        ds = []
        for i in cand:
            d = cnt(i, q)
            ds.append((d, i))
            if trace:
                print(f"    比较 id={i:<2} 距离 {d:.3f}  {RECORDS[i][2]}")
        return sorted(ds)[:k], cnt.n


# ---------------------------------------------------------------------------
# HNSW：分层图。高层节点少、边跨度大，底层包含全部节点。
# 查询从顶层入口出发，每层贪心地走向离查询更近的邻居，逐层下降。
# 与原论文相比的简化：层数可以手工指定；选邻居的启发式不做"候选扩展"和"补足被剪掉的邻居"。
# ---------------------------------------------------------------------------
class HNSW:
    def __init__(self, vectors, M, ef_construction, levels=None, seed=0):
        self.vectors = vectors
        self.M, self.M0, self.efc = M, 2 * M, ef_construction
        if levels is None:  # 层数 = floor(-ln(U) * mL)，mL = 1/ln(M)：每升一层，节点数约降为 1/M
            rng = np.random.default_rng(seed)
            mL = 1 / math.log(M)
            levels = {i: int(-math.log(1 - rng.random()) * mL) for i in range(len(vectors))}
        self.levels = levels
        self.graph = {l: {} for l in range(max(levels.values()) + 1)}
        self.entry, self.top = None, -1
        self.cnt = Counter(vectors)
        for i in range(len(vectors)):
            self._insert(i)

    def _search_layer(self, q, eps, ef, layer, cnt, trace=False):
        """在某一层做最佳优先搜索，返回离 q 最近的 ef 个点 [(距离, id)]，按距离升序。"""
        visited = set(eps)
        cand = [(cnt(e, q), e) for e in eps]  # 小顶堆：待扩展的点
        heapq.heapify(cand)
        res = [(-d, e) for d, e in cand]  # 大顶堆：目前最好的 ef 个
        heapq.heapify(res)
        while cand:
            d, c = heapq.heappop(cand)
            worst = -res[0][0]
            if d > worst:  # 最近的候选都比结果中最远的还远，继续走不会更好
                if trace:
                    print(f"    下一个候选 id={c} 距离 {d:.3f} > 结果中最远的 {worst:.3f}，停止")
                break
            if trace:
                print(f"    扩展 id={c}（距离 {d:.3f}），邻居 {self.graph[layer][c]}")
            for e in self.graph[layer][c]:
                if e in visited:
                    if trace:
                        print(f"      id={e:<2} 已访问，跳过")
                    continue
                visited.add(e)
                de = cnt(e, q)
                worst = -res[0][0]
                if de < worst or len(res) < ef:
                    heapq.heappush(cand, (de, e))
                    heapq.heappush(res, (-de, e))
                    if len(res) > ef:
                        heapq.heappop(res)
                    if trace:
                        print(f"      id={e:<2} 距离 {de:.3f}  加入候选  {RECORDS[e][2] if e < len(RECORDS) else ''}")
                elif trace:
                    print(f"      id={e:<2} 距离 {de:.3f}  比结果中最远的还远，丢弃")
        return sorted((-d, e) for d, e in res)

    def _select(self, q, cands, m):
        """启发式选邻居（原论文算法 4）：按距离从近到远看候选 e，
        只有当 e 离 q 比离所有已选邻居都近时才选它。
        这样邻居会分散在不同方向，图里保留跨簇的"远程边"，避免各簇变成孤岛。"""
        chosen = []
        for d, e in cands:
            if len(chosen) >= m:
                break
            ve = self.vectors[e]
            if all(d < float(np.linalg.norm(ve - self.vectors[r])) for r in chosen):
                chosen.append(e)
        return chosen

    def _insert(self, i):
        q, lv = self.vectors[i], self.levels[i]
        for l in range(lv + 1):
            self.graph[l][i] = []
        if self.entry is None:
            self.entry, self.top = i, lv
            return
        ep = [self.entry]
        for l in range(self.top, lv, -1):  # 比新节点高的层：只贪心找最近的 1 个点
            ep = [self._search_layer(q, ep, 1, l, self.cnt)[0][1]]
        for l in range(min(lv, self.top), -1, -1):  # 新节点所在的层：找邻居、双向连边
            near = self._search_layer(q, ep, self.efc, l, self.cnt)
            limit = self.M0 if l == 0 else self.M
            self.graph[l][i] = self._select(q, near, self.M)
            for e in self.graph[l][i]:
                self.graph[l][e].append(i)
                if len(self.graph[l][e]) > limit:  # 超过上限，重新挑选
                    ve = self.vectors[e]
                    cands = sorted((float(np.linalg.norm(self.vectors[n] - ve)), n) for n in self.graph[l][e])
                    self.graph[l][e] = self._select(ve, cands, limit)
            ep = [e for _, e in near]
        if lv > self.top:
            self.entry, self.top = i, lv

    def search(self, q, k, ef_search, trace=False):
        cnt = Counter(self.vectors)
        ep = [self.entry]
        if trace:
            print(f"  入口节点 id={self.entry}（最高层 {self.top}）")
        for l in range(self.top, 0, -1):
            if trace:
                print(f"  ── 第 {l} 层：贪心前进，只保留 1 个最近点")
            ep = [self._search_layer(q, ep, 1, l, cnt, trace)[0][1]]
            if trace:
                print(f"    本层最近点 id={ep[0]}，带着它下到第 {l - 1} 层")
        if trace:
            print(f"  ── 第 0 层：ef_search={ef_search}，保留 {ef_search} 个最近点")
        return self._search_layer(q, ep, ef_search, 0, cnt, trace)[:k], cnt.n


def title(s):
    print("\n" + "=" * 70 + "\n" + s + "\n" + "=" * 70)


def draw_map(vectors, q):
    """把点和查询点画在 0~10 的格子上（y 轴向上）。"""
    grid = [["  ." for _ in range(11)] for _ in range(11)]
    for i, (x, y) in enumerate(vectors):
        grid[int(round(y))][int(round(x))] = f"{i:>3}"
    grid[int(round(q[1]))][int(round(q[0]))] = "  Q"
    for y in range(10, -1, -1):
        print(f"y={y:>2} " + "".join(grid[y]))
    print("     " + "".join(f"{x:>3}" for x in range(11)) + "   ← x")


def demo():
    vectors = np.array([r[1] for r in RECORDS], dtype=np.float32)
    q = np.array(QUERY_VEC, dtype=np.float32)

    title("一、向量库里存了什么")
    print(f"{'id':<4}{'向量':<12}{'元数据':<14}原文")
    for i, v, t, meta in RECORDS:
        print(f"{i:<4}{fmt(v):<14}{str(meta):<14}{t}")
    print(f"\n查询：「{QUERY_TEXT}」 → 查询向量 {fmt(q)}")
    print("\n位置示意（Q 是查询）：")
    draw_map(vectors, q)

    title("二、Flat：逐条比较")
    res, n = flat_search(vectors, q, 3)
    for d, i in res:
        print(f"  id={i:<2} 距离 {d:.3f}  {RECORDS[i][2]}")
    print(f"  距离计算次数：{n}（库里有几条就算几次）")

    title("三、IVF：先找簇，再在簇里比较")
    ivf = IVF(vectors, n_lists=3, init_ids=[0, 4, 8])
    print("建索引得到的倒排表（簇 → 成员 id）：")
    for c, ids in ivf.lists.items():
        print(f"  簇 {c} 中心 {fmt(ivf.centroids[c])}：{ids}")
    print("查询过程：")
    res, n = ivf.search(q, 3, nprobe=1, trace=True)
    print("  结果：" + "、".join(f"id={i}（{d:.3f}）" for d, i in res))
    print(f"  距离计算次数：{n}（3 次比簇中心 + 4 次比簇内成员）")

    title("四、HNSW：分层图上贪心前进")
    h = HNSW(vectors, M=2, ef_construction=4, levels=DEMO_LEVELS)
    print("建索引得到的图（每层的邻接表，节点→邻居）：")
    for l in range(h.top, -1, -1):
        print(f"  第 {l} 层：" + "  ".join(f"{n}→{h.graph[l][n]}" for n in sorted(h.graph[l])))
    print("查询过程：")
    res, n = h.search(q, 3, ef_search=4, trace=True)
    print("  结果：" + "、".join(f"id={i}（{d:.3f}）" for d, i in res))
    print(f"  距离计算次数：{n}")


def scale():
    title("五、规模实验：20,000 条 32 维随机向量，查 50 次，取 Top-10")
    rng = np.random.default_rng(42)
    n, dim, k = 20_000, 32, 10
    # 生成 50 个簇的数据，比均匀随机更接近真实文本向量的分布
    centers = rng.normal(size=(50, dim)) * 3
    vectors = (centers[rng.integers(0, 50, n)] + rng.normal(size=(n, dim))).astype(np.float32)
    queries = (centers[rng.integers(0, 50, 50)] + rng.normal(size=(50, dim))).astype(np.float32)
    truth = [set(i for _, i in flat_search(vectors, qq, k)[0]) for qq in queries]

    def evaluate(name, fn):
        hits = cost = 0
        for qq, t in zip(queries, truth):
            res, c = fn(qq)
            hits += len(t & {i for _, i in res})
            cost += c
        print(f"  {name:<28} 召回率 {hits / (k * len(queries)):6.1%}   平均距离计算 {cost / len(queries):8.0f} 次")

    print("  建 IVF 索引（256 个簇）……")
    ivf = IVF(vectors, n_lists=256, iters=5)
    print("  建 HNSW 索引（M=16，ef_construction=64，与 pgvector 默认值相同），纯 Python 实现，需要几十秒……")
    h = HNSW(vectors, M=16, ef_construction=64)
    print(f"  HNSW 共 {h.top + 1} 层，各层节点数：" +
          "、".join(f"第 {l} 层 {len(h.graph[l])}" for l in range(h.top, -1, -1)))
    evaluate("Flat", lambda qq: flat_search(vectors, qq, k))
    for p in (1, 4, 16):
        evaluate(f"IVF nprobe={p}", lambda qq, p=p: ivf.search(qq, k, nprobe=p))
    for ef in (10, 32, 128):
        evaluate(f"HNSW ef_search={ef}", lambda qq, ef=ef: h.search(qq, k, ef_search=ef))


if __name__ == "__main__":
    demo()
    if "--scale" in sys.argv:
        scale()
