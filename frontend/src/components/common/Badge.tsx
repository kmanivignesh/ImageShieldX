import React from 'react';

interface BadgeProps {
  type: 'privacy' | 'status' | 'severity';
  value: string;
  className?: string;
}

export const Badge: React.FC<BadgeProps> = ({ type, value, className = '' }) => {
  const getColors = () => {
    const v = value.toUpperCase();

    if (type === 'privacy' || type === 'severity') {
      switch (v) {
        case 'CRITICAL':
          return 'bg-[#FBE8E6] text-[#991B1B] border-[#F8C8C4]';
        case 'HIGH':
          return 'bg-[#F9EAE5] text-[#D97D68] border-[#F1C5BA]';
        case 'MEDIUM':
        case 'GUARDED':
          return 'bg-[#FFF8E6] text-[#B45309] border-[#F2D6A1]';
        case 'LOW':
        default:
          return 'bg-[#E9F0E6] text-[#526B55] border-[#D0DFCB]';
      }
    }

    if (type === 'status') {
      switch (v) {
        case 'VERIFIED':
        case 'RECONSTRUCTED':
        case 'ENCRYPTED':
        case 'DECRYPTED':
        case 'PASSED':
          return 'bg-[#E9F0E6] text-[#24382D] border-[#C3D7BE]';
        case 'TAMPERED':
        case 'TAMPER_DETECTED':
        case 'INVALID_SIGNATURE':
        case 'FAILED':
        case 'TAMPERED_ROI_PAYLOAD':
          return 'bg-[#FBE8E6] text-[#991B1B] border-[#F8C8C4]';
        case 'ANALYZED':
          return 'bg-[#E5F2F1] text-[#477C78] border-[#C8E2E0]';
        default:
          return 'bg-[#F7F6F0] text-[#758078] border-[#E4E7DF]';
      }
    }

    return 'bg-[#F7F6F0] text-[#758078] border-[#E4E7DF]';
  };

  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded text-[11px] font-semibold border ${getColors()} ${className}`}
    >
      {value}
    </span>
  );
};
