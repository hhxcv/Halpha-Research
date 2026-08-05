# 尝试与暴露记录

## 2026-07-28：checkpoint 前

1. 读取当前 L4：暂停增加 Demo 交易次数追逐收益目标，先验证固定规则的费用后预期。
2. 查重现有 BTC 情绪、ETF、宏观、链上、价格、波动、资金费与订单流研究；没有
   现成费用后合格且当前有信号的产品候选。
3. 复用
   `btc-alternative-fear-greed-next-week-source-preflight` 的来源否定结论，
   没有重新下载供应方历史数据。
4. 重新核对 Alternative.me 官方方法页和 API 文档；固定只请求 `limit=1`，
   并保留官方要求的来源归属。
5. 在调用最新值 API、下载固定日期图片、获取 BTC 目标收益或查看任何固定问题结果
   之前，写入 `checkpoint.json` 和 collector 字节身份。
6. 官方文档页面在来源核对时显示了网页当前 headline 值；这属于问题选择前已知的
   当期供应方展示，不是与未来 BTC 收益配对的预测结果。

`pre_checkpoint_target_result_exposure = NONE`

## 2026-07-28：首次捕获失败关闭

1. checkpoint 通过后执行第一次 `capture`。
2. API 与固定日期图片均已只读取得，但 collector 用 `Content-Type` 读取已经规范为
   小写键的响应头，错误判断图片类型；在保存 raw 或追加 capture 清单之前失败关闭。
3. 用同一固定日期 URL 核对 HTTP HEAD：供应方实际返回 `200`、`image/png`，
   PNG 字节魔数检查也已经存在，因此这是 collector 大小写错误，不是来源异常。
4. 仅把读取键修正为 `content-type`，不改变问题、预测值、目标、期限、模型、样本、
   阶段或门槛；更新 checkpoint 中的 collector 字节身份后才允许重试。
5. 此过程没有获取或计算 BTC 未来收益，也没有形成策略、计划或交易。

`target_result_exposure = NONE`

## 2026-07-28：第一条前向输入

1. 更新后的 checkpoint 与 collector 字节身份校验通过。
2. 捕获 `2026-07-27T205615Z-e67c003c13a5` 成功，供应方日期为
   `2026-07-27`，关系为 `FIRST_OBSERVED_VERSION`。
3. API raw 为 208 bytes，
   SHA-256 `e67c003c13a5d17a7d440940281d7f3a1d9f05ce0d76cff12e7d56f8747a084a`；
   固定日期 PNG 为 260,788 bytes，
   SHA-256 `94095b31fc94a5da49ae83aac9e9a3d651219c5c109e4de89016f3e1b4f52853`。
4. `validate` 重新解析 raw 并核对清单：1 次捕获、1 个供应方日期、0 次值修订、
   0 次相同字节重复。
5. 没有获取或计算 BTC 未来收益；没有形成策略、计划、Demo 交易或产品影响。

`target_results_exposed = false`

## 2026-07-28：同日动态字段复核

1. 第二次捕获
   `2026-07-27T205723Z-419d84216084` 仍对应同一供应方日期。
2. 核心值、分类和供应方时间戳未变化，API raw 因
   `time_until_update` 倒计时变化而字节不同，正确归类为
   `SAME_VALUE_DIFFERENT_BYTES`，没有误报 `OBSERVED_VALUE_REVISION`。
3. 两次捕获、一个供应方日期的 raw 与清单复核通过；目标结果仍未打开。

`target_results_exposed = false`
