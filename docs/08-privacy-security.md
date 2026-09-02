# Privacy / Safety / Local-first

## 1. 默认数据边界

默认学习只使用：
- 当前 local workspace；
- 当前项目自带文档、测试；
- 用户选择的 DevMind Vault。

## 2. 外部研究

需要官方文档/互联网资料时：
1. 说明为何当前 Feature 需要外部材料；
2. 询问是否进行外部研究；
3. 不把公司私有代码片段拼进公网搜索查询；
4. 搜索通用技术问题而非私有实现细节。

## 3. Vault 所有权

知识资产保持为用户拥有的 Markdown。不要把唯一版本保存在插件 cache、远端 SaaS 或隐藏 DB。

## 4. 证据隐私

Evidence 默认保存最小必要代码定位：project source、relative path、symbol/line range、用户回答摘要。Knowledge 只复制用户在学习会话中实际看到且确有教学必要的有界代码片段，并就近记录路径与 source commit；不额外复制未展示的大段私有源码。
