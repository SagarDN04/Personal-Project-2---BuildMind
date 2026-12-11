import React from "react";
import { Keyboard, X } from "lucide-react";

interface Props {
  onClose: () => void;
}

const SHORTCUTS = [
  ["V", "Select Tool"],
  ["W", "Wall Drawing Tool"],
  ["R", "Rectangle Room Tool (4-wall atomic batch)"],
  ["D", "Door Placement Tool"],
  ["N", "Window Placement Tool"],
  ["L", "Slab Polygon Tool"],
  ["C", "Column Tool"],
  ["B", "Beam Tool"],
  ["T", "Staircase Tool"],
  ["M", "Measurement Tool"],
  ["Space (Hold)", "Temporary Pan"],
  ["Middle Mouse Drag", "Pan Canvas"],
  ["Mouse Wheel", "Cursor-Centered Zoom"],
  ["Shift (While Drawing)", "Orthogonal Lock"],
  ["Right Click / Escape", "Finish Chain / Exit Walkthrough / Deselect"],
  ["Delete", "Delete Selected Element"],
  ["Ctrl + Z", "Undo"],
  ["Ctrl + Shift + Z / Ctrl + Y", "Redo"],
  ["Ctrl + S", "Verify / Reload Saved State"],
];

export const ShortcutsDialog: React.FC<Props> = ({ onClose }) => (
  <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
    <div className="w-full max-w-md rounded-lg border border-slate-700 bg-slate-900 p-4 text-xs shadow-2xl">
      <div className="mb-3 flex items-center justify-between border-b border-slate-800 pb-2">
        <h3 className="flex items-center gap-2 text-sm font-semibold">
          <Keyboard className="h-4 w-4 text-sky-400" />
          Keyboard Shortcuts
        </h3>
        <button type="button" onClick={onClose} className="rounded p-1 hover:bg-slate-800">
          <X className="h-4 w-4" />
        </button>
      </div>
      <div className="space-y-1.5">
        {SHORTCUTS.map(([keys, desc]) => (
          <div key={keys} className="flex items-center justify-between border-b border-slate-800/60 py-1">
            <span className="text-slate-300">{desc}</span>
            <kbd className="rounded border border-slate-700 bg-slate-950 px-2 py-0.5 font-mono text-[11px] text-sky-300">
              {keys}
            </kbd>
          </div>
        ))}
      </div>
    </div>
  </div>
);
