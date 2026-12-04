import { useEffect, useMemo, useRef, useState } from 'react';
import { Check, ChevronDown, Cloud, Plus } from 'lucide-react';

export type EnvKind = 'local' | 'cloud';

export interface EnvironmentOption {
  id: string;
  /** Display name, e.g. "This computer" or "Default". */
  name: string;
  /** Optional second line, e.g. "Will use Default". */
  hint?: string;
  kind: EnvKind;
}

export interface EnvironmentPickerProps {
  environments?: EnvironmentOption[];
  /** Controlled selection (id). Falls back to internal state when omitted. */
  value?: string;
  defaultValue?: string;
  onChange?: (env: EnvironmentOption) => void;
  onAddSshConnection?: () => void;
  onNewEnvironment?: () => void;
  className?: string;
}

const DEFAULT_ENVIRONMENTS: EnvironmentOption[] = [
  { id: 'this-computer', name: 'This computer', kind: 'local' },
  { id: 'auto', name: 'Auto', hint: 'Will use Default', kind: 'cloud' },
  { id: 'default', name: 'Default', kind: 'cloud' },
];

const GROUPS: { kind: EnvKind; label: string }[] = [
  { kind: 'local', label: 'Local' },
  { kind: 'cloud', label: 'Cloud' },
];

export default function EnvironmentPicker({
  environments = DEFAULT_ENVIRONMENTS,
  value,
  defaultValue = 'auto',
  onChange,
  onAddSshConnection,
  onNewEnvironment,
  className = '',
}: EnvironmentPickerProps) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState('');
  const [internal, setInternal] = useState(defaultValue);
  const rootRef = useRef<HTMLDivElement>(null);
  const searchRef = useRef<HTMLInputElement>(null);

  const selectedId = value ?? internal;
  const selected =
    environments.find((e) => e.id === selectedId) ?? environments[0];

  // Close on outside click / Escape.
  useEffect(() => {
    if (!open) return;
    const onPointerDown = (e: MouseEvent) => {
      if (!rootRef.current?.contains(e.target as Node)) setOpen(false);
    };
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setOpen(false);
    };
    document.addEventListener('mousedown', onPointerDown);
    document.addEventListener('keydown', onKeyDown);
    return () => {
      document.removeEventListener('mousedown', onPointerDown);
      document.removeEventListener('keydown', onKeyDown);
    };
  }, [open]);

  useEffect(() => {
    if (open) {
      setQuery('');
      // Focus the search field the way the real picker does.
      requestAnimationFrame(() => searchRef.current?.focus());
    }
  }, [open]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return environments;
    return environments.filter(
      (e) =>
        e.name.toLowerCase().includes(q) ||
        (e.hint ?? '').toLowerCase().includes(q)
    );
  }, [environments, query]);

  const select = (env: EnvironmentOption) => {
    if (value === undefined) setInternal(env.id);
    onChange?.(env);
    setOpen(false);
  };

  return (
    <div
      ref={rootRef}
      className={`w-[400px] select-none text-[14px] text-[#e6e6e6] ${className}`}
    >
      {/* Current selection */}
      <div className="flex items-center gap-2 rounded-lg bg-[#2a2a2a] px-3 py-2.5 shadow-[0_1px_0_rgba(255,255,255,0.04)_inset]">
        <Cloud className="h-4 w-4 shrink-0 text-[#d4d4d4]" strokeWidth={1.75} />
        <span className="flex-1 truncate">{selected?.name ?? 'Auto'}</span>
        <Check className="h-4 w-4 shrink-0 text-[#e6e6e6]" strokeWidth={2} />
      </div>

      {/* Trigger */}
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-haspopup="listbox"
        aria-expanded={open}
        className="mt-1.5 flex w-full items-center gap-1.5 rounded-lg bg-[#3a3a3a] px-3 py-2.5 text-left transition-colors hover:bg-[#444444] focus:outline-none focus-visible:ring-2 focus-visible:ring-[#3b82f6]/60"
      >
        <span className="flex-1 truncate">Choose environment</span>
        <ChevronDown
          className={`h-4 w-4 shrink-0 text-[#b4b4b4] transition-transform ${
            open ? 'rotate-180' : ''
          }`}
          strokeWidth={1.75}
        />
      </button>

      {/* Menu */}
      {open && (
        <div className="relative">
          <div
            role="listbox"
            className="absolute left-1.5 right-[-12px] top-1.5 z-50 overflow-hidden rounded-xl bg-[#343434] py-1.5 shadow-[0_12px_32px_rgba(0,0,0,0.55)] ring-1 ring-black/40"
          >
            {/* Search */}
            <div className="px-1.5 pb-1.5">
              <input
                ref={searchRef}
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search environments"
                className="w-full rounded-md bg-[#3d3d3d] px-2.5 py-2 text-[14px] text-[#e6e6e6] placeholder:text-[#a8a8a8] focus:outline-none"
              />
            </div>

            {filtered.length === 0 && (
              <div className="px-4 py-3 text-[13px] text-[#9a9a9a]">
                No environments found
              </div>
            )}

            {GROUPS.map(({ kind, label }) => {
              const items = filtered.filter((e) => e.kind === kind);
              if (items.length === 0) return null;
              return (
                <div key={kind}>
                  <div className="px-4 pb-1 pt-2 text-[12px] font-medium text-[#9a9a9a]">
                    {label}
                  </div>
                  {items.map((env) => {
                    const isSelected = env.id === selectedId;
                    return (
                      <button
                        key={env.id}
                        type="button"
                        role="option"
                        aria-selected={isSelected}
                        onClick={() => select(env)}
                        className="flex w-full items-start gap-2 px-4 py-1.5 text-left transition-colors hover:bg-white/[0.06]"
                      >
                        <span className="min-w-0 flex-1">
                          <span className="block truncate">{env.name}</span>
                          {env.hint && (
                            <span className="block truncate text-[12px] text-[#9a9a9a]">
                              {env.hint}
                            </span>
                          )}
                        </span>
                        {isSelected && (
                          <Check
                            className="mt-0.5 h-4 w-4 shrink-0 text-[#4a9eff]"
                            strokeWidth={2}
                          />
                        )}
                      </button>
                    );
                  })}
                  <div className="mx-4 mt-2 border-t border-white/10" />
                </div>
              );
            })}

            {/* Actions */}
            <div className="pt-1">
              <button
                type="button"
                onClick={() => {
                  onAddSshConnection?.();
                  setOpen(false);
                }}
                className="flex w-full items-center gap-2 px-4 py-1.5 text-left transition-colors hover:bg-white/[0.06]"
              >
                <Plus className="h-4 w-4 shrink-0 text-[#d4d4d4]" strokeWidth={1.75} />
                <span>Add SSH connection...</span>
              </button>
              <button
                type="button"
                onClick={() => {
                  onNewEnvironment?.();
                  setOpen(false);
                }}
                className="flex w-full items-center gap-2 px-4 py-1.5 text-left transition-colors hover:bg-white/[0.06]"
              >
                <Plus className="h-4 w-4 shrink-0 text-[#d4d4d4]" strokeWidth={1.75} />
                <span>New environment</span>
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
