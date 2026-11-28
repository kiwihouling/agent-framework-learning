# 08-vector-index：向量库索引演示

用 12 句话和手工设定的二维向量，演示 Flat、IVF、HNSW 三种方式怎么找到同一句话，并逐步打印查询路径。讲解见 [向量库与向量索引](../../docs/03-context/vector-db.md)。

只依赖 numpy：

```powershell
pip install numpy
python vector_index.py           # 12 句话的逐步演示
python vector_index.py --scale   # 追加规模实验：2 万条 32 维向量，比较召回率和计算量（约 20 秒）
```

说明：

- 向量是手工设定的二维坐标，用来画图和手算；真实场景中由 Embedding 模型生成，通常有几百到几千维。
- 距离用欧氏距离（L2）。向量归一化后，L2 与余弦相似度的排序结果一致。
- HNSW 是教学实现：层数可以手工指定；选邻居使用原论文的启发式，但省略了“候选扩展”和“补足被剪掉的邻居”两个选项。生产环境请用 hnswlib、FAISS 或数据库自带的实现。

修改脚本后，请同步更新讲解文档中引用的输出。
