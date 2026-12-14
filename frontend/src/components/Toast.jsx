import React, { useEffect } from 'react';
import { CheckCircle2, AlertCircle, Info, X } from 'lucide-react';

export const Toast = ({ message, type = 'success', onClose, duration = 4000 }) => {
  useEffect(() => {
    if (!message) return;
    const timer = setTimeout(() => {
      onClose();
    }, duration);
    return () => clearTimeout(timer);
  }, [message, duration, onClose]);

  if (!message) return null;

  const typeConfig = {
    success: {
      bg: 'bg-emerald-600/95 text-white border-emerald-400/40 shadow-emerald-900/40',
      icon: <CheckCircle2 className="w-5 h-5 text-white shrink-0" />,
    },
    error: {
      bg: 'bg-red-600/95 text-white border-red-400/40 shadow-red-900/40',
      icon: <AlertCircle className="w-5 h-5 text-white shrink-0" />,
    },
    info: {
      bg: 'bg-brand-600/95 text-white border-brand-400/40 shadow-brand-900/40',
      icon: <Info className="w-5 h-5 text-white shrink-0" />,
    },
  };

  const config = typeConfig[type] || typeConfig.success;

  return (
    <div className="fixed top-6 right-6 z-[9999] max-w-md animate-bounce-short" role="status" aria-live="polite">
      <div
        className={`flex items-center gap-3 px-5 py-4 rounded-2xl border shadow-2xl backdrop-blur-xl ${config.bg} transition-all`}
      >
        {config.icon}
        <span className="text-sm font-semibold tracking-wide flex-1">{message}</span>
        <button
          onClick={onClose}
          aria-label="Close notification"
          className="p-1 rounded-lg hover:bg-white/20 text-white/80 hover:text-white transition-colors focus:outline-none focus:ring-2 focus:ring-white"
        >
          <X className="w-4 h-4" />
        </button>
      </div>
    </div>
  );
};
