import React, { useEffect, useRef, useState } from 'react';
import mermaid from 'mermaid';
import { useTheme } from '../context/ThemeContext';

let diagramCounter = 0;

const MermaidDiagram = ({ chart }) => {
  const { resolvedTheme } = useTheme();
  const svgRef = useRef(null);
  const [svgContent, setSvgContent] = useState('');
  const [renderError, setRenderError] = useState(false);

  useEffect(() => {
    if (!chart) return;

    // Dynamically re-initialize mermaid according to the active theme
    mermaid.initialize({
      startOnLoad: false,
      theme: resolvedTheme === 'dark' ? 'dark' : 'default',
      securityLevel: 'strict',
    });

    const diagramId = `mermaid-diagram-${++diagramCounter}`;
    setRenderError(false);

    mermaid
      .render(diagramId, chart)
      .then(({ svg }) => {
        setSvgContent(svg);
      })
      .catch((err) => {
        console.warn('Mermaid render error:', err);
        setRenderError(true);
      });
  }, [chart, resolvedTheme]);

  if (!chart) return null;

  if (renderError) {
    return (
      <div className="my-6 p-4 bg-gray-50 dark:bg-surface-800/70 border border-gray-200 dark:border-white/10 rounded-xl text-sm text-gray-600 dark:text-gray-400 italic">
        Diagram could not be rendered.
      </div>
    );
  }

  if (!svgContent) return null;

  return (
    <div className="my-6 p-4 bg-white dark:bg-surface-800/80 border border-gray-200 dark:border-white/10 rounded-xl overflow-x-auto shadow-sm flex justify-center transition-colors">
      <div
        ref={svgRef}
        className="mermaid-container"
        dangerouslySetInnerHTML={{ __html: svgContent }}
      />
    </div>
  );
};

export default MermaidDiagram;
