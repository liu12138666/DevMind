---
schema: devmind.knowledge.v1
document_kind: concept
id: kn_demo_transaction
name: 数据库事务
aliases: [Database Transaction, Transaction]
category: backend/database
state: applying
confidence: medium
last_verified: 2026-08-21T10:00:00Z
relations:
  prerequisites: [kn_demo_acid]
  related: [kn_demo_mvcc]
learned_from: [lc_demo_create_order]
---

# 数据库事务

## 我的心智模型
我把事务理解成一个业务操作的原子边界：边界内几个必须一起成立的数据修改，要么一起提交，要么失败时一起回滚。

## 核心知识
- 事务解决多个相关数据修改的原子性和一致性边界问题。
- 工程上需要明确事务边界、失败处理和并发行为。

## 工程应用
- 创建订单 + 扣库存
- 资金转移

## 知识关联
- [[ACID]]
- [[MVCC]]

## 学习来源
- [[Create Order - Demo Project]]

## 学习状态
应用中 · 中等置信度

## 待补缺口
- 仍缺少跨项目迁移证据，不能判定 mastered。
