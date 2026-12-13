import { use as register } from "echarts/core";
import { BarChart, CustomChart, HeatmapChart, PieChart, ScatterChart } from "echarts/charts";
import { TooltipComponent, VisualMapComponent } from "echarts/components";
import { init } from "./line-engine";

register([BarChart, CustomChart, HeatmapChart, PieChart, ScatterChart, TooltipComponent, VisualMapComponent]);

export { init };
