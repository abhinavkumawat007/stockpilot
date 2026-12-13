import { init, use as register } from "echarts/core";
import { BarChart, CustomChart, HeatmapChart, LineChart, PieChart, ScatterChart } from "echarts/charts";
import { GridComponent, TooltipComponent, VisualMapComponent } from "echarts/components";
import { SVGRenderer } from "echarts/renderers";

register([BarChart, CustomChart, HeatmapChart, LineChart, PieChart, ScatterChart, GridComponent, TooltipComponent, VisualMapComponent, SVGRenderer]);

export { init };
