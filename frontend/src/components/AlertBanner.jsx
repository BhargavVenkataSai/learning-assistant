import React from 'react';
import { AlertCircle, CheckCircle, Info, X } from 'lucide-react';

export const AlertBanner = ({ type = 'error', message, onClose }) => {
  if (!message) return null;

  const typeConfig = {
    error: {
      bg: 'bg-red-50 border-red-200 text-red-800 dark:bg-red-500/10 dark:border-red-500/30 dark:text-red-200',
      icon: <AlertCircle className="w-5 h-5 text-red-600 dark:text-red-400 shrink-0" />,
    },
    success: {
      bg: 'bg-emerald-50 border-emerald-200 text-emerald-800 dark:bg-emerald-500/10 dark:border-emerald-500/30 dark:text-emerald-200',
      icon: <CheckCircle className="w-5 h-5 text-emerald-600 dark:text-emerald-400 shrink-0" />,
    },
    info: {
      bg: 'bg-brand-50 border-brand-200 text-brand-800 dark:bg-brand-500/10 dark:border-brand-500/30 dark:text-brand-200',
      icon: <Info className="w-5 h-5 text-brand-600 dark:text-brand-400 shrink-0" />,
    },
  };

  const config = typeConfig[type] || typeConfig.error;

  return (
    <div role={type === 'error' ? 'alert' : 'status'} className={`flex items-center justify-between gap-2 p-4 rounded-xl border ${config.bg} mb-6 transition-colors`}>
      <div className="flex items-center space-x-3">
        {config.icon}
        <span className="min-w-0 break-words text-sm font-semibold">{message}</span>
      </div>
      {onClose && (
        <button
          type="button"
          onClick={onClose}
          aria-label="Dismiss alert"
          className="p-1 rounded-lg hover:bg-black/5 text-gray-500 hover:text-gray-800 dark:hover:bg-white/10 dark:text-gray-400 dark:hover:text-white transition-colors"
        >
          <X className="w-4 h-4" />
        </button>
      )}
    </div>
  );
};
