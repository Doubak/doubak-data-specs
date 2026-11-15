# canonical/v1 —— 解析器的产出格式

**状态：正式规范，`canonical/1.4`。** 九类记录，共用同一套「记录 + 修订」骨架。
（1.1 加了作品的 `cover_url_key`；1.2 加了个人相册与豆瓣小组数据；1.3 加了账号资料；1.4 加了电影同系列目录观测 `fields.series`。）

```
marks.ndjson         一行一条标记（用户写的）      mark.schema.json
subjects.ndjson      一行一个作品（目录数据）      subject.schema.json
broadcasts.ndjson    一行一条广播（用户写的）      broadcast.schema.json
longform.ndjson      一行一篇日记/评论（用户写的） longform.schema.json
doulists.ndjson      一行一个豆列（用户编的）      doulist.schema.json
albums.ndjson        一行一个相册（用户创建）      album.schema.json
group_topics.ndjson  一行一篇小组讨论（用户发布）  group_topic.schema.json
group_joins.ndjson   一行一个加入的小组（用户关系） group_join.schema.json
profile.ndjson       一行一个目标账号（资料观测）    profile.schema.json
```

**豆列这一类的样本最少（5 份），所以它的字段【存在性】可信，「哪类豆列一定有哪个字段」的规律不可信。** 它值得单独成类的理由只有一个：每个条目上挂着用户自己写的**评语**，而那是豆瓣不导出、也无法从档案别处推出来的东西。

设计依据在上一层三份文档里，此处不重复：
[INGESTION.md](../INGESTION.md)（哪些档案能读、能推出什么）、
[IDENTITY.md](../IDENTITY.md)（怎么知道是同一条）、
[FIELDS.md](../FIELDS.md)（能拿到什么、哪些不该拆）。

## 三个自己做的决定

这一层是**设计**，不是测量——前面每条结论都是数出来的，下面这三条不是。

### 1. 修订只在内容变了时追加，不是每次观测追加

实测 2933 条标记 × 6 次抓取 ≈ 17600 次观测，其中**真正的编辑只有 3 次**。按观测追加会让 99.98% 的行是噪音，而「这条什么时候变过」——canonical 存在的理由——反而要从噪音里筛出来。

观测本身没有丢：每条修订带 `observations` 数组，「我们在 T 时刻看到它还是这样」照样可查，而且每一条都能指回 WARC 里的具体字节。

判据是**逐字段摘要**，不是整条摘要——否则改一次评分会让短评也看起来被重写过。

### 2. 一行装下一条记录的全部修订，不拆成两个文件去 join

这个项目选 NDJSON 而不是 protobuf 的理由是「用 `jq` 就能查，永远」。拆成 `records` + `revisions` 两个文件之后，回答任何问题都要先 join，那句承诺就废了一半。

```sh
jq 'select(.subject.id=="1292052")' marks.ndjson    # 这条标记的全部历史
```

修订数量本来就少（实测多数记录只有 1 条），嵌套没有体积问题。

### 3. 用户写的东西与作品目录数据分两个文件

CLAUDE.md 里的硬性推论：两者的留存期限、删除语义、法律处境都不同。混进一张表，「导出你自己的数据」就说不清导的是什么。

同时它也决定了**哪一边是缓存**：作品数据随时可以删掉重新解析（豆瓣还在就能重抓），用户的标记删了就没了。

## 摘要的键，不总是 fields 的键（1.1）

`digests` 逐字段算，**键与 `fields` 的键一致**——只有一处例外，而它是明写出来的：

| 字段 | 有没有摘要 | 因此 |
|---|---|---|
| `subject.fields.cover_url` | **没有** | 它不参与修订判定 |
| `subject.fields.cover_url_key` | 有 | 判据是它 |

起因是实测出来的一件事：豆瓣某个时点会把一张海报挪到另一个 CDN 分片
（`img1` → `img3`，路径一字不变）。它**不是**「每次渲染都不一样」——436197 条图片路径
里，同一份档案内主机不一致的 0 条，589 张海报各只挪过一次、没有一张挪回去——但它照样
让全量真实档案凭空多出 **111 条作品修订**，两版之间唯一的差别就是那个主机。

修法照 bundle 的 `url` / `url_key`：**事实与索引并存，索引不覆盖事实。** `cover_url`
留着页面上原样那一个，`cover_url_key` 抹掉量过的那一族分片主机，判定用后者。
细则、边界与「为什么不干脆改写主机」都写在 `subject.schema.json` 那两个字段的
description 里，一个真实例子在 [examples/subject-cdn-shard.json](examples/subject-cdn-shard.json)。

**一个字段没有摘要，含义是「它不参与修订判定」——这是个决定，不是漏算。** 两者在数据上
长得一模一样，所以 `validate.py` 会核对这组键：少一个报「少了 X 的摘要」，多一个报
「多了 X 的摘要」。没有这条检查的话，「忘了算一个摘要」会静默表现成「这个字段不参与
判定」，而症状是**该开的修订没开**。

## 是不是所有字段都可选？

**不是。** 有一条精确的线：**这个值是从页面上读来的，还是解析器自己知道的。**

| 来源 | 例子 | 必填？ |
|---|---|---|
| 解析器自己知道 | `canonical_version`、`identity_layer`、`parser_version`、`first/last_observed_at`、`observations`、`digests`、`account`、`medium`、`subject.id`、`fields.status` | **必填** |
| 从页面上读来 | `marked_at`、`rating`、`comment`、`tags`、`raw_meta`、`title`、`aliases`、`cover_url` | **一律可选** |

右边那一栏没有例外，依据在 [FIELDS.md](../FIELDS.md)：实测可用率是电影评分 63%、
书评分 34%、音乐短评 0%、游戏评分 51%。把其中任何一个设为必填，都等于宣布某一类
真实数据非法。

`fields.status` 是唯一一个待在 `fields` 里却必填的，因为它其实属于左边那一栏——它来自
`intent`（路线是 `interest.list.movie.collect` 就是「看过」），与页面渲染了什么无关。
哪怕整页被审查成空壳，我们仍然知道请求的是哪条路线。页面上的 `rel="<id>:P|F|N"` 是
第二份编码，用来**交叉校验**，不是取值来源。

### 缺席、null、空串是三件事

```
字段不在        这次没抽到       ← 可能是抽取器跟不上页面了
字段是 null     页面上确实没有   ← 比如未评分，实测电影 37% 如此
字段是空串      有那个位置，内容为空
```

混成一个，每次抽取器改进都会表现为一批假编辑。这也是为什么 `rating: null` 与
「没有 rating 键」不能互换。

## 刻意没有的东西

- **事件表。** 「2026-08-01 从想看变成看过」是比较相邻两条修订算出来的，不存。存下来的话，抽取器改好之后事件不会跟着变对，会永远留着当初那个错误。
- **投影 / 当前状态视图。** 那是缓存，归站点生成器。canonical 里一旦有了可写的当前状态，就有了两个真相来源。
- **完整性字段。** 与 bundle 同理：完整性证据在 `crawl_state` 的连续性证明里，不在这里复述一份可能过期的结论。
- **任何需要推断才能得到的字段。** 拆 `raw_meta`、猜语言标签、补外部链接——全部归 enricher，它的产出带 `source` 与置信度且可以重跑。

## 与 bundle 的生命周期相反

| | `bundle/` | `canonical/` |
|---|---|---|
| 谁写 | 抓取工具 | 解析器 |
| 生命周期 | 用户跑过一次就**冻结** | **随时可以整个删掉重新生成** |
| 改错的代价 | 不可逆 | 重跑一遍 |

所以这里的版本递增比 bundle 那边随意得多。**真正不能改的东西都在 bundle 里**——这正是当初把两者分开的全部意义。

广播的可选 `fields.title` 保存 topic 动态自己的标题；作品卡片名仍用 `target_title`。
没有独立标题时为 `null`，旧记录可缺省。topic 的标题链接存入记录 `url`，
广播身份仍取 `data-sid`，不以 topic 的 `data-aid` 替代。

## 同系列目录观测（canonical/1.4）

subject 的可选 `fields.series` 是豆瓣电影详情页在某次捕获中的列表，
不是全局系列实体，也不是 Enricher 的 `series_of` / `part_of`。不创建标记，不作传递推断。
对象必填 `kind`（当前 douban_same_series）、`source`（当前 embedded_config；
rendered_section 保留给有实证的静态模板）、`items`、`scope`。
词表和对象附加属性开放；未知 kind 不展示，未知 source/scope 不授予完整性。
items 按来源顺序存 movie/id、title（可 null）、可选 season_label（可 null），不重复。
series_url 保存已验证的 movie.douban.com/series/<token>，more_url 为来源线索（不得直接执行）。
claimed_total 为非负整数或 null，不手动减去当前作品。
已见 embedded_config 的数组不含自项，总数包含自项；数组为空且 URL 空/总数 0，
或 URL 存在/总数 1，或非空且无诊断、URL 有效、不含自项且 `items.length + 1 === claimed_total`
时范围为 `complete`，其余数量不一致或局部解析失败为 `partial`。完整仅指该来源，不是所有现实作品。

初次未读 series 省略键和摘要，并在该次 observation.omitted_fields 声明；
后续缺失保留旧值，仍声明省略。null 不是清空，也不由 producer 输出。
info/aliases 继续使用初次未知 null 的旧约定，不能跟随此字段改义。
series 使用普通 fieldDigest；顺序变化产生修订，cover_url 仍是唯一摘要豁免。

先收集有标记列表证据的作品资格，再按观测时间、bundle_id、capture_id、补丁种类
的确定性顺序重放列表/详情稀疏补丁。详情只更新此次实际提取的字段，不能把最新详情
倒灌历史列表。subject 构造自己的 omitted_fields，不复制 mark 的 tags/rating。
详情 observation 指向自己的 capture，authority 为 none；不变列表仍追加观测。
同秒冲突保留并诊断，不声称知道真实先后。

展示当前列表的实证时间必须跨所有 revisions 查找同值、未省略 series 的 observation，
不能使用 subject.last_observed_at 或仅查最后 revision。列表变化与个人标记历史分开，
parser_version 不同不解释为平台编辑。显式坏字段不回退旧列表。
旧 canonical/1.0–1.3 不要求此字段；新字段可被旧 reader 忽略。必须从 WARC 重解析才能
恢复可靠详情时序，禁止在旧 canonical 上补当前数据冒充历史。
