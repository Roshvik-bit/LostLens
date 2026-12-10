export const ITEM_CATEGORIES = [
  { value: "bags_backpacks", label: "Bags & Backpacks" },
  { value: "electronics", label: "Electronics" },
  { value: "phones_accessories", label: "Phones & Accessories" },
  { value: "documents_stationery", label: "Documents & Stationery" },
  { value: "clothing", label: "Clothing" },
  { value: "keys_accessories", label: "Keys & Accessories" },
  { value: "water_bottles_containers", label: "Water Bottles & Containers" },
  { value: "books", label: "Books" },
  { value: "sports_equipment", label: "Sports Equipment" },
  { value: "other", label: "Other" },
] as const;

export function categoryLabel(value: string): string {
  return ITEM_CATEGORIES.find((c) => c.value === value)?.label ?? value;
}
