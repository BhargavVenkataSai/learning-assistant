import React from 'react';

export const LoadingSpinner = ({ size = 'md', text = 'Loading…' }) => {
  const sizes = { sm: 22, md: 38, lg: 56 };
  const dimension = sizes[size] ?? sizes.md;

  return (
    <div className={`study-loader study-loader-${size}`} role="status">
      <img className="study-loader-mark" src={`${import.meta.env.BASE_URL}learning-assistant.png?v=2`} width={dimension} height={dimension} alt="" />
      <span className="study-loader-track" aria-hidden="true" />
      <span className={text ? undefined : 'sr-only'}>{text || 'Loading…'}</span>
    </div>
  );
};
