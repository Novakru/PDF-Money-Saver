# 演示资源

这个目录放的是手工验证用的示例 PDF。

文件说明：
- `generate_demo_pdf.py`：重新生成演示 PDF 的脚本。
- `demo_print_modes.pdf`：8 页演示文件，覆盖单双面拆分的关键情况。

预期结果：
- 单面模式
  第 `1、2、3、8` 页应进入黑白 PDF。
  第 `4、5、6、7` 页应进入彩色 PDF。
- 双面模式
  `(1, 2)` 应进入黑白 PDF。
  `(3, 4)` 应进入彩色 PDF。
  `(5, 6)` 应进入彩色 PDF。
  `(7, 8)` 应进入彩色 PDF。

重新生成命令：

```bash
python resources/generate_demo_pdf.py
```
