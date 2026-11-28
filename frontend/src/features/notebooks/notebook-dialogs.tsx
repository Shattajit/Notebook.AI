"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { TextArea, TextField } from "@/components/ui/field";
import { useToast } from "@/components/ui/toast";
import { describeError } from "@/lib/api/client";
import type { Notebook } from "@/types/api";
import { useCreateNotebook, useUpdateNotebook } from "./hooks";

const schema = z.object({
  title: z.string().trim().min(1, "Give your notebook a title").max(200, "Keep the title under 200 characters"),
  description: z.string().max(2000, "Keep the description under 2000 characters").optional(),
});
type Values = z.infer<typeof schema>;

interface Props {
  open: boolean;
  onClose: () => void;
  /** When set, the dialog edits this notebook instead of creating one. */
  notebook?: Notebook;
  onCreated?: (notebook: Notebook) => void;
}

/** The form lives inside the dialog body, which only mounts while open, so state resets for free. */
function NotebookForm({ onClose, notebook, onCreated }: Omit<Props, "open">) {
  const toast = useToast();
  const create = useCreateNotebook();
  const update = useUpdateNotebook();
  const [error, setError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: { title: notebook?.title ?? "", description: notebook?.description ?? "" },
  });

  const busy = create.isPending || update.isPending;

  const submit = handleSubmit(async (values) => {
    setError(null);
    const description = values.description?.trim() ? values.description.trim() : null;
    try {
      if (notebook) {
        await update.mutateAsync({ id: notebook.id, title: values.title, description });
        toast.success("Notebook updated");
      } else {
        const created = await create.mutateAsync({ title: values.title, description });
        toast.success("Notebook created");
        onCreated?.(created);
      }
      onClose();
    } catch (e) {
      setError(describeError(e));
    }
  });

  return (
    <form onSubmit={submit} noValidate className="space-y-4">
      {error && (
        <p role="alert" className="rounded-lg bg-danger-soft px-3 py-2 text-sm text-danger">
          {error}
        </p>
      )}
      <TextField label="Title" autoFocus {...register("title")} error={errors.title?.message} />
      <TextArea label="Description (optional)" {...register("description")} error={errors.description?.message} />
      <div className="flex justify-end gap-2">
        <Button variant="secondary" onClick={onClose} disabled={busy}>
          Cancel
        </Button>
        <Button type="submit" loading={busy}>
          {notebook ? "Save" : "Create notebook"}
        </Button>
      </div>
    </form>
  );
}

export function NotebookDialog({ open, onClose, notebook, onCreated }: Props) {
  return (
    <Dialog open={open} onClose={onClose} title={notebook ? "Rename notebook" : "New notebook"}>
      <NotebookForm onClose={onClose} notebook={notebook} onCreated={onCreated} />
    </Dialog>
  );
}
