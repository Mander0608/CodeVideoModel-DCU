# Code as Memory 研究进展与源码归档

截至 2026-12-08 的精选归档，补充主仓库的 CVM/DCU 实现。主要包括 Blender 记忆更新、Solar 分段审计和 IR 离线稳定处理。此目录是研究源码与证据快照，不是完整 SolarRenderer 发行版。

- [阶段进展报告](../../PROGRESS_REPORT.md)
- [演示材料索引](../../docs/DEMO_INDEX_20261208_ZH.md)
- [源码与证据哈希清单](source_manifest.json)
- [功能检查与结果证据](evidence/)
- [L3G 存储核验](../../docs/L3G_STORAGE_20261209_ZH.md)：最终表示文件、历史快照归档和额外运行态分别计量。

## 目录与可执行范围

| 目录或文件 | 用途 | 运行条件 |
| --- | --- | --- |
| `tools/select_keyframes.py` | 在显式稳定帧范围内选择待审核关键帧 | Python、NumPy、OpenCV；PNG 序列与含 `c2w_opengl` 的 NPZ |
| `tools/causal_audit_window.py` | 对已构造的 Solar sampler 安装运行审计 | 匹配的 Solar 内部接口与 PyTorch；不是单独 CLI |
| `snapshots/reception_pilot/` | 已知实体建模、审核更新 M1、回归检查和下一段渲染的历史实现 | Blender Python、NumPy/Pillow、原场景与证据资产；需恢复路径和配置 |
| `snapshots/online_scheduler/` | 等待 handoff、检查版本与哈希、调用分段生成 | Linux、ROCm/DCU、匹配的 `render_long.py`、模型环境及外部配置；此目录不含完整运行依赖 |
| `snapshots/ir_stability/` | 既有逆渲染属性的双向离线稳定 | 固定 81 帧、512×288 导出格式；NumPy/OpenCV/Pillow/imageio-ffmpeg |
| `evidence/` | 已有测试、失败记录与运行状态摘要 | 静态记录；不据文件名推断实时运行状态 |

历史脚本保留实验语义；其中机器目录已改为 `/path/to/experiments/` 等占位符，迁移前需配置。部分依赖和媒体未随 Git 分发。`build_complete.py` 属于已知实体补全版本，短试验的实际 M0 还经过后续表面修复，因此不能用该单文件重建最终 M0 的全部字节。

## 使用关键帧工具

在仓库根目录、已具备相应依赖的环境中执行：

```bash
python research/code-as-memory/tools/select_keyframes.py \
  --frames-dir /path/to/stable_frames \
  --camera /path/to/camera_control_full.npz \
  --start 0 --stable-count 340 \
  --output /path/to/review/keyframes.json
```

帧文件名为 `0000.png` 等零起点四位数。`stable-count=340` 表示 F0–339；工具不从目录最新文件猜测稳定进度。后续区间可传入早于 `--start` 的 `--anchor`，保存旧视角作为回归参考。输出仅为候选，不能自动批准写入记忆。相机平移与角度的启发式评分受场景尺度影响，不是统一的几何质量度量。

## 已验证的短程流程

```text
首图及相机 → M0 场景 → F0–128 proxy → Solar 生成
                                         ↓ 审核证据
F128–256 proxy ← 回归检查 ← M1 几何与材质修改
```

本次演示止于新的 proxy，不能据此宣称第二段神经生成或完整回访已经完成。M1 审核通过，首视角变化很小；未知区域补全尚未由该试验证明。另保留早期首段质量未通过的记录。

## 验证归档

```bash
python research/code-as-memory/tools/verify_snapshot.py
```

只使用 Python 标准库，检查导出源码和证据的 SHA256、JSON 可读性及 Python 语法，不加载模型、不占用计算卡。它不验证原始媒体是否仍在实验存储中，也不重新证明模型质量。原始文件哈希与导出文件哈希分开保存，换行规范化和路径替换会改变字节。

## 依赖与许可

本目录不向主推理环境追加安装要求；CPU 工具依赖按已有环境配置。IR 实现的 `stabilize_long.py` 从同目录 `experiment.py` 导入计算函数，不应单独复制。其 `experiment.py` CLI 还依赖历史数据布局，独立运行推荐仅使用 `stabilize_long.py`，并恢复说明中的固定输入格式。

原 CVM 代码、模型和第三方数据继续遵循原许可证。此归档不分发 SolarRenderer 权重、供应商运行时或 DL3DV/Replica 数据，不改变这些资源的授权范围。
