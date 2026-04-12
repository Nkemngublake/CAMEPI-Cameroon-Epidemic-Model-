import type { CSSProperties } from 'react';
import ReactEChartsCore from 'echarts-for-react/lib/core';
import { BarChart, LineChart } from 'echarts/charts';
import {
  GridComponent,
  LegendComponent,
  TitleComponent,
  TooltipComponent,
} from 'echarts/components';
import type { EChartsCoreOption } from 'echarts/core';
import { CanvasRenderer } from 'echarts/renderers';
import * as echarts from 'echarts/core';

echarts.use([
  LineChart,
  BarChart,
  TitleComponent,
  TooltipComponent,
  GridComponent,
  LegendComponent,
  CanvasRenderer,
]);

export default function EChart({
  option,
  style,
  notMerge = true,
}: {
  option: EChartsCoreOption;
  style?: CSSProperties;
  notMerge?: boolean;
}) {
  return (
    <ReactEChartsCore
      echarts={echarts}
      notMerge={notMerge}
      option={option}
      style={style}
    />
  );
}