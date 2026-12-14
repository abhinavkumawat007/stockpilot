import { init, use as register } from "echarts/core";
import { LineChart } from "echarts/charts";
import { GridSimpleComponent } from "echarts/components";
import { SVGRenderer } from "echarts/renderers";

register([LineChart, GridSimpleComponent, SVGRenderer]);

export { init };
