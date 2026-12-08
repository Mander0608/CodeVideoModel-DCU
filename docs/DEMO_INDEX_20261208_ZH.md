# Code as Memory 演示材料索引

本索引用相对实验根目录定位原始材料；视频与大型场景未上传到 GitHub。材料根目录在整理机器上为 `D:/Experiments/`，工作记录位于研究工作区。服务器或另一台电脑需先恢复这些资产，不能直接点击本地演示端口复现。

## 推荐观看顺序

| 顺序 | 展示内容 | 原材料位置或定位方式 | 可支持的结论 |
| --- | --- | --- | --- |
| 1 | 接待区 M0 proxy 与首段生成 | `Solar-CodeMemo-1377-SCNet1-20261208/reception/closed_loop/round_00/`；`generated_review.jpg` | 已有首段生成及视觉审核 |
| 2 | 新观察表面与被接受的证据 | 上述目录 `face_review/accepted_evidence.jpg` 和 `surface_review.jpg` | 有选择地写入材质与几何，未接受整面污染投影 |
| 3 | M0 与 M1 的四视角回归 | `reception/closed_loop/memory_M1/regression_comparison.jpg` 和 `regression_gate.json` | 所检查视角的修改影响有记录 |
| 4 | M1 产生的下一段 proxy | `reception/closed_loop/round_01/` 中 RGB、mask 与 `memory_dependency.json` | 新记忆已用于结构视频渲染 |
| 5 | 教室窗口设置对照 | 工作区 `Classroom-Revisit8-20261107/solar_final_v7_20261128/window2_left_return_20261202/outputs/comparison_proxy_w6_w2_496.mp4` | 本轨迹局部外观改善，同时保留漂移问题 |
| 6 | 酒店场景扩展 | `Replica-Spatial-Expansion-20261205/hotel_0/codememo_online_stage1/solar/result_340.mp4`；工作区 `Hotel-CodeMemo-Online-20261208/memory_update_v002.json` | 首段结果与新几何版本；不能替代完整回访 |

接待区历史展示页路由为 `/codememo-closed-loop/`，正式长段展示页为 `/codememo-closed-loop-344/`。这些路由依赖本地展示服务，未部署到 GitHub Pages；不作为对外可访问链接。

原归档记录三份演示视频为 `M0_proxy.mp4`、`generated.mp4`、`M1_next_proxy.mp4`，每份 129 帧。文件可能位于展示包中而非上述原始目录，交接时以 [视频 SHA256](../research/code-as-memory/evidence/reception_pilot.json) 核对。报告中的数字引用原记录，本次未重新解码全部历史媒体。

## 演示解说要点

先展示首段结构输入与模型输出，再说明接受和拒绝了哪些证据，最后展示 M1 回归图与下一段 proxy。强调这是一次经过审核的局部记忆更新：已知场景可以持久保存和按相机查询，但全自动建模、未知空间补全和完整长路线一致性尚不能由这一段演示证明。
