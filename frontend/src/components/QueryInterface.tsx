'use client';

import { useState, useEffect } from 'react';
import { Search, MessageSquare, Send, Loader, FileText } from 'lucide-react';

interface QueryResult {
  id: string;
  text: string;
  sources: string[];
  reasoning: string;
  timestamp: Date;
}

export default function QueryInterface() {
  const [query, setQuery] = useState('');
  const [results, setResults] = useState<QueryResult[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [streamingText, setStreamingText] = useState('');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim() || isLoading) return;

    setIsLoading(true);
    setStreamingText('');

    try {
      const response = await fetch('/api/query/stream', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          query: query.trim(),
          include_reasoning: true,
        }),
      });

      if (!response.ok) {
        throw new Error('Query failed');
      }

      const reader = response.body?.getReader();
      if (!reader) {
        throw new Error('No response body');
      }

      let accumulatedText = '';
      let sources: string[] = [];
      let reasoning = '';

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        const chunk = new TextDecoder().decode(value);
        const lines = chunk.split('\n');

        for (const line of lines) {
          if (line.startsWith('data: ')) {
            try {
              const data = JSON.parse(line.slice(6));
              
              if (data.type === 'token') {
                accumulatedText += data.content;
                setStreamingText(accumulatedText);
              } else if (data.type === 'sources') {
                sources = data.content;
              } else if (data.type === 'reasoning') {
                reasoning = data.content;
              } else if (data.type === 'done') {
                const newResult: QueryResult = {
                  id: Math.random().toString(36).substr(2, 9),
                  text: accumulatedText,
                  sources,
                  reasoning,
                  timestamp: new Date(),
                };
                setResults(prev => [newResult, ...prev]);
                setStreamingText('');
              }
            } catch (error) {
              console.error('Error parsing SSE data:', error);
            }
          }
        }
      }
    } catch (error) {
      console.error('Query error:', error);
    } finally {
      setIsLoading(false);
      setQuery('');
    }
  };

  const formatTimestamp = (date: Date) => {
    return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  };

  return (
    <div className="flex flex-col h-full">
      {/* Header */}
      <div className="border-b border-gray-200 p-4">
        <h2 className="text-2xl font-bold flex items-center">
          <MessageSquare className="mr-2" />
          Natural Language Query
        </h2>
        <p className="text-gray-600 mt-1">
          Ask questions about your documents using natural language
        </p>
      </div>

      {/* Query Form */}
      <div className="p-4 border-b border-gray-200">
        <form onSubmit={handleSubmit} className="flex space-x-2">
          <div className="flex-1 relative">
            <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 text-gray-400 h-4 w-4" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Ask a question about your documents..."
              className="w-full pl-10 pr-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent"
              disabled={isLoading}
            />
          </div>
          <button
            type="submit"
            disabled={!query.trim() || isLoading}
            className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed flex items-center"
          >
            {isLoading ? (
              <Loader className="h-4 w-4 animate-spin" />
            ) : (
              <Send className="h-4 w-4" />
            )}
          </button>
        </form>
      </div>

      {/* Results */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {/* Streaming Response */}
        {streamingText && (
          <div className="bg-blue-50 border border-blue-200 rounded-lg p-4">
            <div className="flex items-center mb-2">
              <Loader className="h-4 w-4 animate-spin text-blue-600 mr-2" />
              <span className="text-sm font-medium text-blue-700">Generating response...</span>
            </div>
            <div className="text-gray-700 whitespace-pre-wrap">{streamingText}</div>
          </div>
        )}

        {/* Previous Results */}
        {results.map((result) => (
          <div key={result.id} className="bg-white border border-gray-200 rounded-lg p-4 shadow-sm">
            {/* Response Text */}
            <div className="mb-4">
              <div className="text-gray-700 whitespace-pre-wrap leading-relaxed">
                {result.text}
              </div>
            </div>

            {/* Sources */}
            {result.sources.length > 0 && (
              <div className="mb-4">
                <h4 className="text-sm font-medium text-gray-900 mb-2 flex items-center">
                  <FileText className="h-4 w-4 mr-1" />
                  Sources
                </h4>
                <div className="space-y-1">
                  {result.sources.map((source, index) => (
                    <div key={index} className="text-sm text-blue-600 hover:text-blue-800 cursor-pointer">
                      {source}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Reasoning */}
            {result.reasoning && (
              <div className="mb-4">
                <details className="group">
                  <summary className="text-sm font-medium text-gray-700 cursor-pointer hover:text-gray-900">
                    Show reasoning
                  </summary>
                  <div className="mt-2 text-sm text-gray-600 bg-gray-50 p-3 rounded">
                    {result.reasoning}
                  </div>
                </details>
              </div>
            )}

            {/* Timestamp */}
            <div className="flex justify-between items-center text-xs text-gray-500 border-t border-gray-100 pt-2">
              <span>{formatTimestamp(result.timestamp)}</span>
            </div>
          </div>
        ))}

        {/* Empty State */}
        {results.length === 0 && !streamingText && (
          <div className="text-center py-12">
            <MessageSquare className="mx-auto h-12 w-12 text-gray-400 mb-4" />
            <h3 className="text-lg font-medium text-gray-900 mb-2">No queries yet</h3>
            <p className="text-gray-500">
              Start by asking a question about your uploaded documents
            </p>
          </div>
        )}
      </div>
    </div>
  );
}