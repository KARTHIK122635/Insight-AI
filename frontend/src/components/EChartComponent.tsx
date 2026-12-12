import React, { useEffect, useRef } from 'react';
import { init, use } from 'echarts/core';
import { BarChart, FunnelChart, GraphChart, LineChart, PieChart, RadarChart, ScatterChart } from 'echarts/charts';
import { GridComponent, LegendComponent, RadarComponent, TitleComponent, TooltipComponent } from 'echarts/components';
import { CanvasRenderer } from 'echarts/renderers';

use([
  TitleComponent,
  TooltipComponent,
  LegendComponent,
  GridComponent,
  BarChart,
  FunnelChart,
  GraphChart,
  LineChart,
  PieChart,
  RadarChart,
  ScatterChart,
  RadarComponent,
  CanvasRenderer,
]);

interface EChartComponentProps {
  options: any;
  className?: string;
  onEvents?: Record<string, (params: any) => void>;
  allowExport?: boolean;
}

export const EChartComponent: React.FC<EChartComponentProps> = ({
  options,
  className = 'chart-box',
  onEvents,
  allowExport = true,
}) => {
  const chartRef = useRef<HTMLDivElement | null>(null);
  const instanceRef = useRef<any>(null);

  useEffect(() => {
    if (!chartRef.current) return;

    if (!instanceRef.current) {
      instanceRef.current = init(chartRef.current, 'dark', {
        renderer: 'canvas',
      });
    }

    if (options) {
      const mergedOptions = {
        backgroundColor: 'transparent',
        ...options,
      };
      instanceRef.current.setOption(mergedOptions, true);
    }

    if (onEvents && instanceRef.current) {
      Object.entries(onEvents).forEach(([eventName, handler]) => {
        instanceRef.current?.off(eventName);
        instanceRef.current?.on(eventName, handler);
      });
    }

    const handleResize = () => {
      instanceRef.current?.resize();
    };

    window.addEventListener('resize', handleResize);
    const resizeObserver = new ResizeObserver(() => {
      instanceRef.current?.resize();
    });
    if (chartRef.current) {
      resizeObserver.observe(chartRef.current);
    }

    return () => {
      window.removeEventListener('resize', handleResize);
      resizeObserver.disconnect();
      if (instanceRef.current) {
        instanceRef.current.dispose();
        instanceRef.current = null;
      }
    };
  }, [options, onEvents]);

  const handleExportPng = () => {
    if (!instanceRef.current) return;
    const isLight = !document.documentElement.classList.contains('dark');
    const url = instanceRef.current.getDataURL({
      type: 'png',
      pixelRatio: 2,
      backgroundColor: isLight ? '#ffffff' : '#0f172a',
    });
    const a = document.createElement('a');
    a.href = url;
    a.download = `insightai_chart_${Date.now()}.png`;
    a.click();
  };

  return (
    <div className="relative group/chart">
      {allowExport && (
        <button
          type="button"
          onClick={handleExportPng}
          title="Export chart as PNG"
          className="opacity-0 group-hover/chart:opacity-100 focus:opacity-100 transition-opacity absolute top-1 right-1 z-10 px-2 py-1 rounded-lg bg-slate-900/80 border border-slate-700 text-[10px] font-mono text-slate-300 hover:text-white"
        >
          PNG
        </button>
      )}
      <div ref={chartRef} className={className} />
    </div>
  );
};

export default EChartComponent;
