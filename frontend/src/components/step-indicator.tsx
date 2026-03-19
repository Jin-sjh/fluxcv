"use client";

import { CheckCircle, Circle, Loader2 } from "lucide-react";
import { motion } from "framer-motion";

interface Step {
  id: string;
  title: string;
  description: string;
}

interface StepIndicatorProps {
  steps: Step[];
  currentStep: string;
  completedSteps: string[];
}

export function StepIndicator({ steps, currentStep, completedSteps }: StepIndicatorProps) {
  const currentIndex = steps.findIndex(s => s.id === currentStep);

  return (
    <div className="flex items-center justify-center gap-2 mb-6">
      {steps.map((step, index) => {
        const isCompleted = completedSteps.includes(step.id);
        const isCurrent = step.id === currentStep;
        const isPast = currentIndex > index;

        return (
          <div key={step.id} className="flex items-center">
            <motion.div
              initial={{ scale: 0.9, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              transition={{ delay: index * 0.1 }}
              className={`
                flex items-center gap-2 px-4 py-2 rounded-full transition-all
                ${isCurrent 
                  ? 'bg-blue-600 text-white shadow-lg shadow-blue-200' 
                  : isCompleted 
                    ? 'bg-green-100 text-green-700' 
                    : isPast
                      ? 'bg-slate-100 text-slate-500'
                      : 'bg-slate-50 text-slate-400'
                }
              `}
            >
              {isCompleted ? (
                <CheckCircle className="w-4 h-4" />
              ) : isCurrent ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <Circle className="w-4 h-4" />
              )}
              <span className="text-sm font-medium">{step.title}</span>
            </motion.div>
            
            {index < steps.length - 1 && (
              <div 
                className={`
                  w-8 h-0.5 mx-1
                  ${isPast || isCompleted ? 'bg-green-300' : 'bg-slate-200'}
                `}
              />
            )}
          </div>
        );
      })}
    </div>
  );
}

export const RESUME_STEPS: Step[] = [
  {
    id: 'profile',
    title: '信息录入',
    description: '完善个人信息、教育背景、经历等'
  },
  {
    id: 'jd-input',
    title: 'JD输入',
    description: '粘贴目标职位描述'
  },
  {
    id: 'jd-analysis',
    title: '匹配分析',
    description: 'AI分析匹配度和Gap'
  },
  {
    id: 'resume-preview',
    title: '简历预览',
    description: '查看生成的简历'
  },
  {
    id: 'evaluation',
    title: 'AI评价',
    description: '获取优化建议'
  },
  {
    id: 'optimization',
    title: '对话优化',
    description: '逐项优化简历'
  }
];
