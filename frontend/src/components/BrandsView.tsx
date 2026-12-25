import { formatLanguage } from "../formatters";
import type { BrandConfigItem } from "../types";

interface BrandsViewProps {
  brands: BrandConfigItem[];
}

export function BrandsView({ brands }: BrandsViewProps) {
  return (
    <div className="flex-1 overflow-y-auto p-6">
      <div className="mx-auto max-w-4xl rounded-xl border border-neutral-200 bg-white">
        <div className="border-b border-neutral-200 px-5 py-3.5">
          <h2 className="text-sm font-semibold text-neutral-900">Pilot Brand Configurations</h2>
          <p className="mt-0.5 text-xs text-neutral-500">
            Allowed recovery actions, tone, and supported languages per D2C brand.
          </p>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-neutral-100 text-[11px] font-medium text-neutral-400">
              <tr>
                <th className="px-5 py-3">Brand</th>
                <th className="px-5 py-3">Tone</th>
                <th className="px-5 py-3">Allowed Actions</th>
                <th className="px-5 py-3">Languages</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-neutral-100">
              {brands.map((b) => (
                <tr key={b.brand_name} className="hover:bg-neutral-50/60">
                  <td className="px-5 py-3 font-medium text-neutral-900">{b.brand_name}</td>
                  <td className="px-5 py-3 text-neutral-600">{b.tone.replace(/_/g, " ")}</td>
                  <td className="px-5 py-3">
                    <div className="flex flex-wrap gap-1">
                      {b.allowed_actions.map((a) => (
                        <span
                          key={a}
                          className="rounded-md bg-neutral-100 px-2 py-0.5 text-[11px] text-neutral-700"
                        >
                          {a}
                        </span>
                      ))}
                    </div>
                  </td>
                  <td className="px-5 py-3 text-neutral-600">
                    {b.enabled_languages.map((l) => formatLanguage(l)).join(", ")}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
