import { init, use as register } from "echarts/core";
import { LineChart } from "echarts/charts";
import { GridComponent } from "echarts/components";
import { SVGRenderer } from "echarts/renderers";

register([LineChart, GridComponent, SVGRenderer]);

export { init };
