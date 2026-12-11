import type { LengthDisplayUnit } from "@buildmind/schema";

export const METERS_PER_FOOT = 0.3048;
export const METERS_PER_INCH = 0.0254;
export const SQFT_PER_SQM = 10.763910416709722;

const FT_IN_REGEX =
  /^\s*([+-]?\d+(?:\.\d+)?)\s*(?:ft|feet|foot|')\s*(?:([+-]?\d+(?:\.\d+)?)\s*(?:in|inch|inches|"))?\s*$/i;
const SINGLE_UNIT_REGEX =
  /^\s*([+-]?\d+(?:\.\d+)?)\s*(m|meter|meters|mm|millimeter|millimeters|cm|centimeter|centimeters|ft|feet|foot|'|in|inch|inches|")?\s*$/i;

/**
 * Parse architectural length text ('5 m', '5000 mm', '12 ft 6 in', "12' 6\"") into SI meters.
 */
export function parseLengthToMeters(
  rawValue: string,
  defaultUnit: LengthDisplayUnit = "m"
): number {
  if (typeof rawValue !== "string" || !rawValue.trim()) {
    throw new Error("Length input cannot be empty.");
  }
  const text = rawValue.trim();

  const ftIn = FT_IN_REGEX.exec(text);
  if (ftIn && ftIn[2] !== undefined) {
    const feet = Number(ftIn[1]);
    const inches = Number(ftIn[2]);
    if (!Number.isFinite(feet) || !Number.isFinite(inches) || feet < 0 || inches < 0) {
      throw new Error(`Invalid feet-inches measurement: '${rawValue}'.`);
    }
    return feet * METERS_PER_FOOT + inches * METERS_PER_INCH;
  }

  const single = SINGLE_UNIT_REGEX.exec(text);
  if (!single) {
    throw new Error(`Unrecognized length format: '${rawValue}'.`);
  }

  const num = Number(single[1]);
  if (!Number.isFinite(num) || num < 0) {
    throw new Error(`Length must be finite and non-negative: '${rawValue}'.`);
  }

  const unit = (single[2] ?? defaultUnit).toLowerCase();
  switch (unit) {
    case "m":
    case "meter":
    case "meters":
      return num;
    case "mm":
    case "millimeter":
    case "millimeters":
      return num / 1000.0;
    case "cm":
    case "centimeter":
    case "centimeters":
      return num / 100.0;
    case "ft":
    case "feet":
    case "foot":
    case "'":
      return num * METERS_PER_FOOT;
    case "in":
    case "inch":
    case "inches":
    case '"':
      return num * METERS_PER_INCH;
    default:
      throw new Error(`Unsupported length unit '${unit}'.`);
  }
}

export function formatLength(meters: number, unit: LengthDisplayUnit): string {
  if (!Number.isFinite(meters)) return "—";
  switch (unit) {
    case "m":
      return `${meters.toFixed(2)} m`;
    case "cm":
      return `${(meters * 100).toFixed(1)} cm`;
    case "mm":
      return `${Math.round(meters * 1000)} mm`;
    case "ft":
    case "in": {
      const totalInches = meters / METERS_PER_INCH;
      let feet = Math.floor(totalInches / 12);
      let inches = totalInches - feet * 12;
      if (inches >= 11.95) {
        feet += 1;
        inches = 0;
      }
      const inStr = Math.abs(inches - Math.round(inches)) < 0.05
        ? String(Math.round(inches))
        : inches.toFixed(1);
      return `${feet}' ${inStr}"`;
    }
  }
}

export function formatArea(sqm: number, unit: "sqm" | "sqft"): string {
  if (!Number.isFinite(sqm)) return "—";
  if (unit === "sqft") {
    return `${(sqm * SQFT_PER_SQM).toFixed(2)} sq.ft`;
  }
  return `${sqm.toFixed(2)} m²`;
}
