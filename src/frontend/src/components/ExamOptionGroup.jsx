// 2026-12-02 - smart-voca - 시험 옵션(출제 방향·문제 형식)의 선택지 목록과 라디오 버튼 묶음. 시험 화면과 설정의 시험 기본값이 함께 쓴다 (이슈 #28)
// 파일 위치: src/frontend/src/components/ExamOptionGroup.jsx
export const DIRECTIONS = [
  { value: 'mixed', label: '섞어서' },
  { value: 'en_to_ko', label: '영어 → 한글' },
  { value: 'ko_to_en', label: '한글 → 영어' },
]
export const FORMATS = [
  { value: 'mixed', label: '섞어서' },
  { value: 'short', label: '단답형' },
  { value: 'choice', label: '4지선다' },
]

/** 라디오 버튼 묶음: 한 가지만 고르는 선택지 */
export default function OptionGroup({ legend, name, options, value, onChange }) {
  return (
    <fieldset className="exam-options">
      <legend>{legend}</legend>
      {options.map((option) => (
        <label key={option.value} className="exam-option">
          <input type="radio" name={name} value={option.value} checked={value === option.value}
            onChange={() => onChange(option.value)} />
          <span>{option.label}</span>
        </label>
      ))}
    </fieldset>
  )
}
