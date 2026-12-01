---
title: 向量库与向量索引
layer: C2
components: [C2.5, C2.6]
status: draft
updated: 2026-11-28
---

# 向量库与向量索引

> 一句话定义：向量库专门存储向量，并能快速找出与查询向量"最像"的若干条；向量索引是让这种查找不必逐条比较的数据结构。

## 定义与定位

**是什么**：Embedding 模型把一段文本变成一串数字（向量），意思相近的文本，向量的距离也近。向量库保存这些向量及其原文、元数据，接收一个查询向量，返回距离最近的 K 条，即最近邻搜索（KNN）。

**解决什么问题**：最朴素的做法是把查询和库里每条向量都算一遍距离。100 万条 1024 维向量，一次查询约需 10 亿次乘加；到千万、上亿条时就慢得无法使用。向量索引用**近似最近邻（ANN，Approximate Nearest Neighbor）**算法，牺牲少量准确率，把计算量降低几十到上千倍。

**在五层架构中的位置**：向量库本身不属于 harness，而是 harness 调用的外部存储。它支撑两个组件：

| 组件 | 关系 |
|---|---|
| C2.6 上下文组装与裁剪 | RAG 离线建库的第 ⑥ 步"入库"、在线的第 ⑧ 步"多路召回"中的向量检索，见 [RAG](rag.md) |
| C2.5 记忆 | 动态长期记忆可以用向量检索实现；本机的 pi-hermes-memory 选择了全文检索，没有用向量 |

## 核心内容

### 一、向量库里存了什么

一条记录由四部分组成：

| 字段 | 示例 | 作用 |
|---|---|---|
| id | `0` | 主键 |
| 向量 | `[2.0, 8.0]`（真实场景通常 384～4096 维） | 用于计算相似度 |
| 原文 | "一线城市普通员工住宿标准 500 元/晚" | 命中后返回给模型 |
| 元数据 | `{"kb": "财务", "page": 12}` | 过滤、权限、引用来源 |

**相似度度量**：

| 度量 | 含义 | 说明 |
|---|---|---|
| 余弦相似度（Cosine） | 两个向量的夹角，只看方向 | 文本检索最常用 |
| 内积（Dot Product） | 方向加长度 | 向量归一化后与余弦等价 |
| 欧氏距离（L2） | 两点间的直线距离 | 向量归一化后与余弦排序一致 |

用哪一种由 Embedding 模型决定，模型说明里会写；用错会明显降低检索效果。

**与普通数据库的区别**：

| | 普通数据库 | 向量库 |
|---|---|---|
| 查询 | `WHERE city = '上海'`，精确匹配 | "找和这个向量最像的 10 条"，相似度匹配 |
| 索引 | B+ 树，按值排序 | ANN 索引：聚类、图、量化 |
| 结果 | 命中或不命中 | 按相似度排序，**永远会返回 K 条**，哪怕都不相关 |

最后一行是 RAG 需要阈值和重排序的原因：向量库自己不会告诉你"其实没找到"。

### 二、实例：一次查询怎么找到这句话

下面的数据和输出都来自 [`examples/08-vector-index/vector_index.py`](../../examples/08-vector-index/vector_index.py)，可以自己运行复现。

**1. 库里的数据**

12 句话，分属财务、IT、人事三个主题。为了能画图和手算，向量只有 2 维，且是手工设定的：假设 Embedding 模型把差旅类内容放在左上，IT 类放在右上，人事类放在下方。

```text
id  向量          元数据           原文
0   (2, 8)        {'kb': '财务'}  一线城市普通员工住宿标准 500 元/晚
1   (3, 9)        {'kb': '财务'}  出差交通优先乘坐高铁二等座
2   (1, 7)        {'kb': '财务'}  超标部分需部门负责人事先审批
3   (3, 7.5)      {'kb': '财务'}  出差补贴每天 100 元
4   (8, 8.5)      {'kb': 'IT'}    VPN 连不上请先重启客户端
5   (7, 9)        {'kb': 'IT'}    新电脑通过 IT 服务台申请
6   (9, 7.5)      {'kb': 'IT'}    账号密码每 90 天强制修改
7   (8, 7)        {'kb': 'IT'}    打印机驱动在软件中心下载
8   (4, 2)        {'kb': '人事'}  年假天数按工龄计算
9   (5, 1)        {'kb': '人事'}  病假需提供医院证明
10  (6, 2.5)      {'kb': '人事'}  婚假为 10 个工作日
11  (5, 3)        {'kb': '人事'}  加班可在一个月内调休
```

查询"出差住酒店一晚能报多少钱"，假设 Embedding 模型给出的查询向量是 `(2.3, 8.3)`。注意查询和 id=0 没有一个词相同，但向量很近：

```text
y= 9   .  .  .  1  .  .  .  5  .  .  .
y= 8   .  .  Q  3  .  .  .  .  4  6  .
y= 7   .  2  .  .  .  .  .  .  7  .  .
y= 6   .  .  .  .  .  .  .  .  .  .  .
 …
y= 3   .  .  .  .  . 11  .  .  .  .  .
y= 2   .  .  .  .  8  . 10  .  .  .  .
y= 1   .  .  .  .  .  9  .  .  .  .  .
       0  1  2  3  4  5  6  7  8  9 10   ← x
```

**2. Flat：逐条比较（标准答案）**

```text
  id=0  距离 0.424  一线城市普通员工住宿标准 500 元/晚
  id=1  距离 0.990  出差交通优先乘坐高铁二等座
  id=3  距离 1.063  出差补贴每天 100 元
  距离计算次数：12（库里有几条就算几次）
```

Flat 没有索引，结果 100% 准确，常作为评估其他索引的标准答案。

**3. IVF：先找簇，再在簇里比较**

建索引时用 k-means 把向量聚成 3 个簇，每个簇一张成员列表，这就是"倒排表"（inverted file）。**IVF 索引的样子就是：几个簇中心 + 每个簇的成员 id 列表。**

```text
建索引得到的倒排表（簇 → 成员 id）：
  簇 0 中心 (2.25, 7.88)：[0, 1, 2, 3]
  簇 1 中心 (8, 8)：[4, 5, 6, 7]
  簇 2 中心 (5, 2.12)：[8, 9, 10, 11]
```

查询时先和 3 个簇中心比，只翻最近的 `nprobe` 个簇：

```text
  查询到簇 0 中心 (2.25, 7.88) 的距离 = 0.428
  查询到簇 1 中心 (8, 8) 的距离 = 5.708
  查询到簇 2 中心 (5, 2.12) 的距离 = 6.739
  nprobe=1，只翻簇 [0]，候选 id = [0, 1, 2, 3]
    比较 id=0  距离 0.424  一线城市普通员工住宿标准 500 元/晚
    比较 id=1  距离 0.990  出差交通优先乘坐高铁二等座
    比较 id=2  距离 1.838  超标部分需部门负责人事先审批
    比较 id=3  距离 1.063  出差补贴每天 100 元
  结果：id=0（0.424）、id=1（0.990）、id=3（1.063）
  距离计算次数：7（3 次比簇中心 + 4 次比簇内成员）
```

IT 和人事两个簇的 8 条记录完全没有比较。风险是：如果正确答案恰好落在相邻的簇里，`nprobe=1` 就会漏掉它，所以要调大 `nprobe`。

**4. HNSW：在分层图上贪心前进**

HNSW（Hierarchical Navigable Small World）把向量连成一张多层的图。**HNSW 索引的样子就是：每一层的邻接表（每个节点连着哪几个邻居）+ 一个入口节点。**

- 第 0 层包含全部节点，边较短，连接附近的点。
- 越往上节点越少，边跨度越大，像高速公路。每个节点的最高层数随机生成，概率按层指数递减。
- 本例为了可复现，手工指定：节点 6 在第 2 层（入口），节点 1、6、9 在第 1 层。每个节点在第 1 层以上最多连 M=2 个邻居，第 0 层最多连 2M=4 个。

```text
  第 2 层：6→[]
  第 1 层：1→[6]  6→[1, 9]  9→[6]
  第 0 层：0→[1, 2, 3]  1→[0, 4, 5]  2→[0]  3→[0, 8, 10]  4→[1, 5, 6]  5→[4, 1, 7]
          6→[4, 7]  7→[6, 5]  8→[3, 9, 11]  9→[8, 10]  10→[9, 3, 11]  11→[10, 8]
```

注意 `1→[0, 4, 5]`、`3→[0, 8, 10]` 这样的跨簇边。选邻居时用了启发式规则：只有当候选点离自己比离已选的邻居都近时才连它。这样邻居会分散在不同方向，各簇之间保留"远程边"，不会变成孤岛。

查询过程（`ef_search=4`：第 0 层同时保留 4 个当前最好的结果；第 2 层的输出有缩写）：

```text
  入口节点 id=6（最高层 2）
  ── 第 2 层：只有 6 自己，直接下到第 1 层
  ── 第 1 层：贪心前进，只保留 1 个最近点
    扩展 id=6（距离 6.748），邻居 [1, 9]
      id=1  距离 0.990  加入候选  出差交通优先乘坐高铁二等座
      id=9  距离 7.783  比结果中最远的还远，丢弃
    扩展 id=1（距离 0.990），邻居 [6]
      id=6  已访问，跳过
    本层最近点 id=1，带着它下到第 0 层
  ── 第 0 层：ef_search=4，保留 4 个最近点
    扩展 id=1（距离 0.990），邻居 [0, 4, 5]
      id=0  距离 0.424  加入候选  一线城市普通员工住宿标准 500 元/晚
      id=4  距离 5.704  加入候选  VPN 连不上请先重启客户端
      id=5  距离 4.752  加入候选  新电脑通过 IT 服务台申请
    扩展 id=0（距离 0.424），邻居 [1, 2, 3]
      id=1  已访问，跳过
      id=2  距离 1.838  加入候选  超标部分需部门负责人事先审批
      id=3  距离 1.063  加入候选  出差补贴每天 100 元
    扩展 id=3（距离 1.063），邻居 [0, 8, 10]
      id=0  已访问，跳过
      id=8  距离 6.525  比结果中最远的还远，丢弃
      id=10 距离 6.880  比结果中最远的还远，丢弃
    扩展 id=2（距离 1.838），邻居 [0]
      id=0  已访问，跳过
    下一个候选 id=5 距离 4.752 > 结果中最远的 1.838，停止
  结果：id=0（0.424）、id=1（0.990）、id=3（1.063）
```

逐步解读：

1. **高层定方向**：入口 6 在 IT 区，离查询很远。第 1 层只有 3 个节点，一步就跳到了差旅区的 1，这就是"高速公路"的作用。
2. **底层精确找**：第 0 层从 1 出发，维护两个集合：候选集（待扩展的点，按距离从近到远）和结果集（目前最好的 `ef` 个）。每次取最近的候选，看它的邻居；比结果集里最远的还近就加入。
3. **id=4、5 为什么先被加入、后来又没进结果**：一开始结果集不满 4 个，远点也会先收进来；随着更近的 0、2、3 出现，它们被挤了出去。
4. **何时停止**：最近的候选（id=5，4.752）都比结果集里最远的（1.838）还远，再走下去不可能更好，搜索结束。
5. **这个小例子里 HNSW 也算了 12 次距离**，和 Flat 一样。数据太少看不出优势，规模大时差距才明显，见下一节。

### 三、规模实验：索引到底省了多少

同一个脚本加 `--scale` 参数：2 万条 32 维向量（50 个簇），查询 50 次，取 Top-10，以 Flat 结果为标准答案计算召回率。

| 索引与参数 | 召回率 | 平均距离计算次数 |
|---|---|---|
| Flat | 100.0% | 20000 |
| IVF（256 簇）nprobe=1 | 41.8% | 359 |
| IVF nprobe=4 | 92.0% | 618 |
| IVF nprobe=16 | 100.0% | 1551 |
| HNSW（M=16，ef_construction=64）ef_search=10 | 89.2% | 211 |
| HNSW ef_search=32 | 97.6% | 341 |
| HNSW ef_search=128 | 100.0% | 474 |

可以看出：

- **HNSW 只算了 474 次就达到 100% 召回**，约为 Flat 的 1/42。
- **参数就是准确率和速度的旋钮**：`nprobe`、`ef_search` 越大越准，也越慢。
- HNSW 一共建了 5 层，各层节点数为 1、5、91、1235、20000，每升一层大约减少到 1/16（即 1/M）。

### 四、主流索引算法

| 索引 | 原理 | 关键参数 | 速度 | 准确率 | 内存 | 适合规模 |
|---|---|---|---|---|---|---|
| Flat | 逐条比较 | 无 | 慢 | 100% | 原始向量 | 几十万以内 |
| IVF | 聚类，只查最近的几个簇 | `nlist` 簇数、`nprobe` 查几个簇 | 快 | 随 nprobe 提高 | 原始向量 + 簇中心 | 百万到千万 |
| HNSW | 分层图，贪心前进 | `M` 邻居数、`ef_construction`、`ef_search` | 很快 | 高 | **原始向量 + 图，占用大** | 百万到千万，最通用 |
| PQ / IVF-PQ | 把向量切段，每段用码本编号代替，压缩几十倍 | 段数、码本大小 | 很快 | 中，有压缩损失 | **很小** | 亿级 |
| DiskANN | 图放在 SSD，内存只放压缩向量 | 图度数、搜索宽度 | 快 | 高 | 小，主要占 SSD | 亿级以上 |

同类的压缩手段还有标量量化（SQ，float32 压成 int8）和二值量化（每维 1 bit），可以和 HNSW、IVF 组合使用。

### 五、怎么评价一个索引

没有统一的"索引标准"，但有统一的评价口径，看三项指标的权衡：

1. **召回率（Recall@K）**：返回的 K 条里有多少是真正的最近邻，以 Flat 结果为标准答案。
2. **QPS 与延迟**：每秒处理多少次查询、单次查询多久。
3. **内存与建索引时间**。

三者不能同时最优，调参就是在它们之间取舍。公开基准有 [ann-benchmarks](https://ann-benchmarks.com) 和 [VectorDBBench](https://github.com/zilliztech/VectorDBBench)。

另外两件事也没有统一标准：各家的 API 不同，没有类似 SQL 的通用查询语言；不同 Embedding 模型生成的向量不能互相比较，换模型就要重建整个库。

## 开源实例

### 实例一：hnswlib，HNSW 的参考实现

- **来源**：[nmslib/hnswlib](https://github.com/nmslib/hnswlib)（Apache-2.0），`hnswlib/hnswalg.h`，commit `ca42672`（最新标签 v0.9.0）。HNSW 论文第一作者 Yury Malkov 参与维护，许多向量库的 HNSW 以它为参考。
- **摘录一：第 0 层每个节点在内存里的布局**

  ```cpp
  maxM0_ = M_ * 2;
  size_links_level0_ = maxM0_ * sizeof(tableint) + sizeof(linklistsizeint);
  size_data_per_element_ = size_links_level0_ + data_size_ + sizeof(labeltype);
  offsetData_ = size_links_level0_;
  mult_ = 1 / log(1.0 * M_);
  ```

  解读：第 0 层所有节点放在一块连续内存里，每个节点占同样大小：`[邻居个数 + 最多 2M 个邻居 id][向量本身][外部 id]`。第 1 层以上的邻接表另外存在 `linkLists_` 中。这就是"HNSW 索引长什么样"的物理答案，也解释了它为什么占内存：M=16 时，每个节点在第 0 层就要多存 32 个 4 字节的邻居 id。`mult_ = 1/ln(M)` 就是层数生成公式里的系数，与示例脚本一致。

- **摘录二：第 0 层搜索的主循环（`searchBaseLayerST`，有删节）**

  ```cpp
  while (!candidate_set.empty()) {
      std::pair<dist_t, tableint> current_node_pair = candidate_set.top();
      dist_t candidate_dist = -current_node_pair.first;
      flag_stop_search = candidate_dist > lowerBound;   // 最近的候选都比结果中最远的还远
      if (flag_stop_search) break;
      candidate_set.pop();
      int *data = (int *) get_linklist0(current_node_id);
      for (size_t j = 1; j <= size; j++) {               // 遍历邻居
          int candidate_id = *(data + j);
          if (!(visited_array[candidate_id] == visited_array_tag)) {
              visited_array[candidate_id] = visited_array_tag;
              dist_t dist = fstdistfunc_(data_point, currObj1, dist_func_param_);
              // 比结果中最远的近，或结果不满 ef 个，就加入候选集和结果集
  ```

  解读：与第二节的逐步过程一一对应：两个优先队列（候选集 `candidate_set`、结果集 `top_candidates`），访问标记，"最近候选比结果中最远的还远就停止"。

- **摘录三：选邻居的启发式（`getNeighborsByHeuristic2`）**

  ```cpp
  for (std::pair<dist_t, tableint> second_pair : return_list) {
      dist_t curdist = fstdistfunc_(getDataByInternalId(second_pair.second),
                                    getDataByInternalId(curent_pair.second), dist_func_param_);
      if (curdist < dist_to_query) { good = false; break; }
  }
  if (good) return_list.push_back(curent_pair);
  ```

  解读：候选点离某个已选邻居比离新节点还近，就不选它。这正是示例里出现跨簇边的原因。示例脚本第一版只取最近的 M 个，规模实验（当时参数 M=8、ef_construction=32）在 ef_search=128 时召回率只有 73%；同样参数改用这个启发式后升到 94.6%。聚簇明显的数据里，只连最近的邻居会让各簇变成孤岛。

### 实例二：pgvector，在 PostgreSQL 里用向量索引

- **来源**：[pgvector/pgvector](https://github.com/pgvector/pgvector)（PostgreSQL License），`README.md`，commit `26b1afd`（最新标签 v0.8.7）
- **摘录**：

  ```sql
  CREATE EXTENSION vector;
  CREATE TABLE items (id bigserial PRIMARY KEY, embedding vector(3));
  SELECT * FROM items ORDER BY embedding <-> '[3,1,2]' LIMIT 5;    -- 没有索引时就是 Flat

  CREATE INDEX ON items USING hnsw (embedding vector_l2_ops) WITH (m = 16, ef_construction = 64);
  SET hnsw.ef_search = 100;                                         -- 默认 40

  CREATE INDEX ON items USING ivfflat (embedding vector_l2_ops) WITH (lists = 100);
  SET ivfflat.probes = 10;
  ```

- **解读**：
  - 向量就是表里的一列，原文和元数据放在同一张表的其他列，"一条记录"就是一行。
  - 距离用运算符表示：`<->` 是 L2，`<#>` 是负内积，`<=>` 是余弦距离。建索引时的操作符类（`vector_l2_ops`、`vector_cosine_ops`）必须与查询用的运算符一致，否则不会走索引。
  - `m`、`ef_construction`、`ef_search`、`lists`、`probes` 与第四节的参数一一对应，示例脚本的规模实验也采用了它的默认值 `m=16, ef_construction=64`。
  - **过滤的坑**：README 原文写道，近似索引的过滤发生在索引扫描**之后**。如果 `WHERE` 条件只匹配 10% 的行，默认 `ef_search=40` 时平均只能拿回约 4 行。对策是开启迭代索引扫描（iterative index scans）、建部分索引或分区。

### 对比

| | hnswlib | pgvector |
|---|---|---|
| 形态 | C++ / Python 库，只管向量 | PostgreSQL 扩展，向量是表的一列 |
| 索引 | HNSW | HNSW、IVFFlat |
| 原文与元数据 | 自己另外存 | 与向量同表，可以 `JOIN`、加事务 |
| 过滤 | 支持传入过滤函数，在搜索过程中判断 | `WHERE` 在索引扫描后执行，需要注意结果变少 |
| 适合 | 嵌入到自己的程序或向量库中 | 已经在用 PostgreSQL、数据量在千万以内 |

## 要点与常见误区

1. **向量库永远会返回 K 条结果**，相似度再低也会返回，"没找到"要靠阈值和重排序来判断。
2. **默认选 HNSW**，主要调 `ef_search`；内存不够再考虑量化或 DiskANN。
3. **百万条以内不必上专门的向量库**：pgvector、Chroma，甚至 Flat 暴力检索都够用。
4. **度量必须与 Embedding 模型一致**，建索引的操作符类必须与查询的距离运算符一致。
5. **过滤加近似索引会让结果变少**，见 pgvector 实例。
6. **估算内存**：100 万条 × 1024 维 × 4 字节 ≈ 3.8 GB，这只是原始向量；HNSW 每个节点在第 0 层还要多存 2M 个邻居 id。
7. 坑：换了 Embedding 模型却没有重建索引；只看召回率不看延迟，或者只看延迟不看召回率；用公开基准的结论代替自己数据上的实测。

## 概念辨析

| 概念 | 是什么 | 例子 |
|---|---|---|
| Embedding 模型 | 把文本变成向量的模型 | BGE-M3、Qwen3-Embedding |
| 向量索引 | 加速最近邻查找的数据结构与算法 | Flat、IVF、HNSW、PQ |
| 向量索引库 | 实现索引算法的程序库，不管持久化和权限 | FAISS、hnswlib |
| 向量库（向量数据库） | 在索引之上提供存储、增删改查、过滤、持久化、分布式的完整系统 | Milvus、Qdrant、pgvector |

三者的关系：Embedding 模型生成向量，向量库存储向量，向量库内部用某种向量索引加速查询。

## 产品对比

| 产品 | 类型 | 特点 |
|---|---|---|
| FAISS | 索引库（Meta） | 实现了几乎所有索引类型，很多向量库的底层都用它 |
| hnswlib | 索引库 | HNSW 的参考实现，轻量 |
| Milvus | 专用向量库 | 功能最全，支持分布式，适合大规模数据 |
| Qdrant | 专用向量库 | Rust 编写，元数据过滤能力强 |
| Weaviate | 专用向量库 | 自带混合检索 |
| Chroma | 轻量向量库 | 嵌入式使用，上手最简单，适合原型 |
| pgvector | PostgreSQL 扩展 | 已用 PostgreSQL 时直接加上 |
| Elasticsearch / OpenSearch | 搜索引擎 | 底层是 Lucene 的 HNSW，关键词和向量混合检索方便 |

## 代码示例

[`examples/08-vector-index`](../../examples/08-vector-index/)：只依赖 numpy，实现 Flat、IVF、HNSW，打印第二节的逐步查询过程；加 `--scale` 参数运行第三节的规模实验。

## 关联与参考

- 相关知识点：
  - [RAG 检索增强生成](rag.md)：向量库在离线入库、在线召回中的位置
  - [五层架构与组件清单](../07-architecture/five-layers.md)：C2.5 记忆、C2.6 上下文组装与裁剪
- 参考资料：
  - Malkov & Yashunin，[*Efficient and robust approximate nearest neighbor search using Hierarchical Navigable Small World graphs*](https://arxiv.org/abs/1603.09320)（2016）：HNSW 原论文，启发式选邻居为文中算法 4
  - [nmslib/hnswlib](https://github.com/nmslib/hnswlib)
  - [pgvector/pgvector](https://github.com/pgvector/pgvector)
  - [facebookresearch/faiss](https://github.com/facebookresearch/faiss)
  - [ann-benchmarks](https://ann-benchmarks.com)、[VectorDBBench](https://github.com/zilliztech/VectorDBBench)：索引与向量库的公开基准
