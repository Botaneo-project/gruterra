// Targeted backport of upstream ZS-304Z definition from v26.122.0 (MIT).
// Sources: Koenkk/zigbee-herdsman-converters src/devices/tuya.ts and src/lib/tuya.ts.
// No radio commands, calibration writes, debounce or raw soil filtering added.
import * as tuya from 'zigbee-herdsman-converters/lib/tuya';
import {presets as e, access as ea} from 'zigbee-herdsman-converters/lib/exposes';
// Compatibility helpers copied from upstream twosComplementWithBitsizeScaled(8).
const signed8Converter = (scale=1) => ({
    to: (value) => value*scale < 0 ? value*scale+256 : value*scale,
    from: (value) => (value>=128 ? value-256 : value)/scale,
});
const signed8=signed8Converter();
const signed8Scaled10=signed8Converter(10);
export default {
        zigbeeModel: ["ZS-304Z"],
        model: "ZS-304Z",
        vendor: "Arteco",
        description: "Soil moisture sensor",
        extend: [tuya.modernExtend.tuyaBase({dp: true})],
        exposes: [
            e.soil_moisture(),
            tuya.exposes.soilCalibration(),
            e
                .binary("soil_moisture_warning", ea.STATE, true, false)
                .withDescription("True when soil moisture is below the configured warning threshold")
                .withCategory("diagnostic"),
            e
                .numeric("soil_moisture_warning_threshold", ea.STATE_SET)
                .withValueMin(0)
                .withValueMax(100)
                .withValueStep(1)
                .withUnit("%")
                .withDescription("Soil moisture percentage below which the soil moisture warning activates")
                .withCategory("config"),
            tuya.exposes.soilSampling(),
            e.temperature(),
            tuya.exposes.temperatureCalibration(),
            e.humidity(),
            tuya.exposes.humidityCalibration(),
            e.illuminance(),
            e
                .numeric("illuminance_calibration", ea.STATE_SET)
                .withValueMin(0)
                .withValueMax(10000)
                .withValueStep(10)
                .withUnit("lx")
                .withDescription("Illuminance calibration"),
            e.enum("water_warning", ea.STATE, ["none", "alarm"]).withDescription("Water shortage warning").withCategory("diagnostic"),
            e
                .enum("battery_state", ea.STATE, ["low", "middle", "high"])
                .withDescription("low: 16.67%, middle:16.68-83.33%, high: 83.34-100%")
                .withCategory("diagnostic"),
        ],
        meta: {
            tuyaDatapoints: [
                [3, "soil_moisture", tuya.valueConverter.raw],
                [5, "temperature", tuya.valueConverter.divideBy10],
                [14, "battery_state", tuya.valueConverterBasic.lookup({low: tuya.enum(0), middle: tuya.enum(1), high: tuya.enum(2)})],
                [101, "humidity", tuya.valueConverter.raw],
                [102, "illuminance", tuya.valueConverter.multiplyBy10],
                [103, "soil_sampling", tuya.valueConverter.raw],
                [104, "soil_calibration", signed8],
                [105, "humidity_calibration", signed8],
                [106, "illuminance_calibration", tuya.valueConverter.multiplyBy10],
                [107, "temperature_calibration", signed8Scaled10],
                // DP 110 is asymmetric: device reports the warning state, but setting it configures the threshold.
                // First entry is used for incoming reports, the second one for setting.
                [110, "soil_moisture_warning", {from: tuya.valueConverter.raw.from}],
                [110, "soil_moisture_warning_threshold", {to: tuya.valueConverter.raw.to}],
                [111, "water_warning", tuya.valueConverterBasic.lookup({none: tuya.enum(0), alarm: tuya.enum(1)})],
            ],
        },
};
