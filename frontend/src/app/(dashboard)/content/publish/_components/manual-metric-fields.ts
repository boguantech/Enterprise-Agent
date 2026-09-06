"use client";

import { createElement, type ChangeEvent } from "react";
import type { PlatformMetricCatalogField } from "@/lib/api/publish";

type ManualMetricFieldsProps = {
  fields: PlatformMetricCatalogField[];
  values: Record<string, string>;
  unavailable: Record<string, boolean>;
  unitLabel: (field: PlatformMetricCatalogField) => string;
  labelForField: (field: PlatformMetricCatalogField) => string;
  onValueChange: (key: string, value: string) => void;
  onUnavailableChange: (key: string, unavailable: boolean) => void;
};

export function ManualMetricFields({
  fields,
  values,
  unavailable,
  unitLabel,
  labelForField,
  onValueChange,
  onUnavailableChange,
}: ManualMetricFieldsProps) {
  return createElement(
    "div",
    { className: "grid gap-3 md:grid-cols-2", "data-testid": "manual-metric-fields" },
    ...fields.map((field) => {
      const provisional = field.requiredness === "provisional";
      const isUnavailable = Boolean(unavailable[field.key]);
      const unit = unitLabel(field);
      return createElement(
        "div",
        {
          key: field.key,
          className: `rounded-xl border p-3 ${provisional ? "border-slate-200 bg-slate-50" : "border-slate-200 bg-white"}`,
          "data-metric-key": field.key,
          "data-requiredness": field.requiredness,
        },
        createElement(
          "div",
          { className: "flex items-start justify-between gap-3" },
          createElement(
            "label",
            { className: "block min-w-0 flex-1 space-y-1.5" },
            createElement(
              "span",
              { className: "flex flex-wrap items-center gap-1.5 text-xs font-semibold text-slate-700" },
              `${labelForField(field)}${unit ? `（${unit}）` : ""}`,
              field.requiredness === "required_when_visible"
                ? createElement("span", { className: "text-red-500" }, "必填")
                : null,
              provisional
                ? createElement("span", { className: "rounded bg-slate-200 px-1.5 py-0.5 text-[10px] text-slate-500" }, "待验证")
                : null,
            ),
            createElement("input", {
              type: "number",
              min: "0",
              step: field.value_type === "count" ? "1" : "0.01",
              value: values[field.key] ?? "",
              disabled: provisional || isUnavailable,
              onChange: (event: ChangeEvent<HTMLInputElement>) => onValueChange(field.key, event.target.value),
              className: "w-full rounded-lg border border-gray-300 px-3 py-2 text-sm outline-none transition-all duration-200 focus:border-blue-500 focus:ring-2 focus:ring-blue-500 disabled:bg-slate-100",
            }),
          ),
        ),
        !provisional
          ? createElement(
              "label",
              { className: "mt-2 flex items-center gap-2 text-xs text-slate-500" },
              createElement("input", {
                type: "checkbox",
                checked: isUnavailable,
                onChange: (event: ChangeEvent<HTMLInputElement>) => onUnavailableChange(field.key, event.target.checked),
                className: "h-4 w-4 rounded border-slate-300 text-blue-600 focus:ring-blue-500",
              }),
              "平台未提供",
            )
          : null,
      );
    }),
  );
}
