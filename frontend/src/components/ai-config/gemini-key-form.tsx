"use client";

import { ProviderKeyForm } from "@/components/ai-config/provider-key-form";
import type { AIStatusResponse } from "@/types/api";

interface GeminiKeyFormProps {
  onConfigured?: (status: AIStatusResponse) => void;
}

export function GeminiKeyForm({ onConfigured }: GeminiKeyFormProps) {
  return <ProviderKeyForm onConfigured={onConfigured} />;
}
