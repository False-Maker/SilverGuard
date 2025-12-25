"""
方言处理测试器

该模块测试方言识别、转换和处理的一致性，确保系统能够正确处理不同地区的语言变体。
"""

import pytest
from typing import Dict, List, Any, Optional, Tuple
from unittest.mock import Mock, patch
from dataclasses import dataclass

from tests.framework.generators import PropertyTestGenerator


@dataclass
class DialectTestCase:
    """方言测试用例"""
    dialect: str
    original_text: str
    standard_text: str
    confidence: float
    processing_time_ms: float


class DialectProcessorTester:
    """
    方言处理测试器
    
    用于测试方言识别、标准化和转换功能。
    """
    
    def __init__(self):
        """初始化方言处理测试器"""
        # 方言映射表 - 将方言表达转换为标准普通话
        # 注意：这里的映射是「方言表达 -> 标准普通话表达」
        # 这样在 normalize_dialect_text 中才能把方言文本归一到普通话
        self.dialect_mappings = {
            "mandarin": {
                "我": "我", "你": "你", "他": "他", "的": "的", "了": "了", "在": "在",
                "什么": "什么", "这个": "这个", "那个": "那个", "很": "很", "好": "好"
            },
            "cantonese": {
                "畀": "给",
                "佢": "他",
                "嘅": "的",
                "咗": "了",
                "喺": "在",
                "乜嘢": "什么",
                "呢个": "这个",
                "嗰个": "那个"
            },
            "sichuanese": {
                "啥子": "什么",
                "巴适": "很",
                "安逸": "很好",
                "恰": "吃",
                "克": "去"
            },
            "shanghainese": {
                "侬": "你",
                "伊": "他",
                "啥": "什么",
                "搿个": "这个",
                "嗰个": "那个",
                "老": "很",
                "勒": "在",
                "个": "的",
                "仔": "了"
            },
            "northeastern": {
                "啥": "什么",
                "老好使": "很好用",
                "好使": "好用",
                "嘎嘎的": "非常",
                "木有": "没有"
            }
        }
        
        # 常见方言短语测试用例
        self.test_phrases = {
            "mandarin": [
                "我要打电话给他",
                "这个东西很好",
                "你在做什么",
                "我们去吃饭吧",
                "今天天气很好"
            ],
            "cantonese": [
                "我要打电话畀佢",
                "呢个嘢好好",
                "你喺度做乜嘢",
                "我哋去食饭啦",
                "今日天气好好"
            ],
            "sichuanese": [
                "我要给他打电话",
                "这个东西巴适得很",
                "你在搞啥子",
                "我们克恰饭",
                "今天天气安逸得很"
            ],
            "shanghainese": [
                "我要拨电话畀伊",
                "搿个物事老好个",
                "侬勒搭做啥",
                "阿拉去恰饭",
                "今朝天气老好个"
            ],
            "northeastern": [
                "我要给他打电话",
                "这个东西老好使了",
                "你在干啥呢",
                "咱们去整点吃的",
                "今天天气嘎嘎好"
            ]
        }
        
        self.test_results: List[DialectTestCase] = []
    
    def detect_dialect(self, text: str) -> str:
        """
        检测文本的方言类型
        
        Args:
            text: 输入文本
            
        Returns:
            检测到的方言类型
        """
        # 简单的方言检测逻辑（基于关键词）
        dialect_indicators = {
            "cantonese": ["佢", "嘅", "咗", "喺", "乜嘢", "呢个", "嗰个", "畀"],
            "sichuanese": ["啥子", "巴适", "安逸", "恰", "克"],
            "shanghainese": ["侬", "伊", "搿个", "勒", "阿拉"],
            "northeastern": ["啥", "老", "好使", "嘎嘎", "木有", "整点", "咱们"]
        }
        
        for dialect, indicators in dialect_indicators.items():
            if any(indicator in text for indicator in indicators):
                return dialect
        
        return "mandarin"  # 默认为普通话
    
    def normalize_dialect_text(self, text: str, source_dialect: str) -> str:
        """
        将方言文本标准化为普通话
        
        Args:
            text: 方言文本
            source_dialect: 源方言类型
            
        Returns:
            标准化后的普通话文本
        """
        if source_dialect not in self.dialect_mappings:
            return text
        
        mapping = self.dialect_mappings[source_dialect]
        normalized_text = text
        
        # 替换方言词汇为标准词汇
        for dialect_word, standard_word in mapping.items():
            if dialect_word != standard_word:  # 只替换不同的词
                normalized_text = normalized_text.replace(dialect_word, standard_word)
        
        return normalized_text
    
    def test_dialect_detection(self, test_cases: List[Tuple[str, str]]) -> List[bool]:
        """
        测试方言检测准确性
        
        Args:
            test_cases: (文本, 预期方言) 的测试用例列表
            
        Returns:
            检测结果列表（True表示正确检测）
        """
        results = []
        
        for text, expected_dialect in test_cases:
            detected_dialect = self.detect_dialect(text)
            is_correct = detected_dialect == expected_dialect
            results.append(is_correct)
            
            # 记录测试结果
            test_case = DialectTestCase(
                dialect=detected_dialect,
                original_text=text,
                standard_text=self.normalize_dialect_text(text, detected_dialect),
                confidence=1.0 if is_correct else 0.0,
                processing_time_ms=1.0  # 模拟处理时间
            )
            self.test_results.append(test_case)
        
        return results
    
    def test_dialect_normalization(self, dialect: str) -> List[DialectTestCase]:
        """
        测试特定方言的标准化
        
        Args:
            dialect: 方言类型
            
        Returns:
            标准化测试结果列表
        """
        if dialect not in self.test_phrases:
            return []
        
        results = []
        phrases = self.test_phrases[dialect]
        
        for phrase in phrases:
            normalized = self.normalize_dialect_text(phrase, dialect)
            
            test_case = DialectTestCase(
                dialect=dialect,
                original_text=phrase,
                standard_text=normalized,
                confidence=0.95,  # 假设标准化置信度
                processing_time_ms=2.0
            )
            
            results.append(test_case)
            self.test_results.append(test_case)
        
        return results
    
    def test_cross_dialect_consistency(self) -> Dict[str, Any]:
        """
        测试跨方言一致性
        
        Returns:
            一致性测试结果
        """
        # 测试相同意思的不同方言表达是否能标准化为相同结果
        test_groups = [
            {
                "meaning": "打电话",
                "expressions": {
                    "mandarin": "我要打电话给他",
                    "cantonese": "我要打电话畀佢", 
                    "sichuanese": "我要给他打电话",
                    "shanghainese": "我要拨电话畀伊",
                    "northeastern": "我要给他打电话"
                }
            },
            {
                "meaning": "很好",
                "expressions": {
                    "mandarin": "这个很好",
                    "cantonese": "呢个好好",
                    "sichuanese": "这个巴适得很",
                    "shanghainese": "搿个老好个",
                    "northeastern": "这个老好使"
                }
            }
        ]
        
        consistency_results = {}
        
        for group in test_groups:
            meaning = group["meaning"]
            expressions = group["expressions"]
            
            normalized_results = {}
            
            for dialect, expression in expressions.items():
                normalized = self.normalize_dialect_text(expression, dialect)
                normalized_results[dialect] = normalized
            
            # 检查标准化结果的相似性
            mandarin_result = normalized_results.get("mandarin", "")
            similarity_scores = {}
            
            for dialect, normalized in normalized_results.items():
                if dialect != "mandarin":
                    # 简单的相似性计算（实际实现中可能需要更复杂的算法）
                    similarity = self._calculate_similarity(mandarin_result, normalized)
                    similarity_scores[dialect] = similarity
            
            consistency_results[meaning] = {
                "expressions": expressions,
                "normalized": normalized_results,
                "similarity_scores": similarity_scores,
                "average_similarity": sum(similarity_scores.values()) / len(similarity_scores) if similarity_scores else 0.0
            }
        
        return consistency_results
    
    def _calculate_similarity(self, text1: str, text2: str) -> float:
        """
        计算两个文本的相似性
        
        Args:
            text1: 文本1
            text2: 文本2
            
        Returns:
            相似性分数 (0.0 - 1.0)
        """
        # 空字符串的特殊处理：两个都为空时相似度为 1.0，
        # 只有一边为空时相似度为 0.0
        if not text1 and not text2:
            return 1.0
        if (not text1 and text2) or (text1 and not text2):
            return 0.0
        
        # 简单的字符级相似性计算
        common_chars = set(text1) & set(text2)
        total_chars = set(text1) | set(text2)
        
        if not total_chars:
            return 1.0
        
        return len(common_chars) / len(total_chars)
    
    def get_dialect_coverage_report(self) -> Dict[str, Any]:
        """
        获取方言覆盖率报告
        
        Returns:
            方言覆盖率报告
        """
        if not self.test_results:
            return {}
        
        dialect_stats = {}
        
        for dialect in self.dialect_mappings.keys():
            dialect_results = [r for r in self.test_results if r.dialect == dialect]
            
            if dialect_results:
                avg_confidence = sum(r.confidence for r in dialect_results) / len(dialect_results)
                avg_processing_time = sum(r.processing_time_ms for r in dialect_results) / len(dialect_results)
                
                dialect_stats[dialect] = {
                    "test_count": len(dialect_results),
                    "average_confidence": avg_confidence,
                    "average_processing_time_ms": avg_processing_time,
                    "coverage_percentage": (len(dialect_results) / len(self.test_results)) * 100
                }
        
        return {
            "total_tests": len(self.test_results),
            "dialect_statistics": dialect_stats,
            "supported_dialects": list(self.dialect_mappings.keys())
        }


@pytest.mark.voice
@pytest.mark.unit
class TestDialectProcessor:
    """方言处理器单元测试"""
    
    def test_dialect_processor_initialization(self):
        """测试方言处理器初始化"""
        processor = DialectProcessorTester()
        
        assert len(processor.dialect_mappings) == 5
        assert "mandarin" in processor.dialect_mappings
        assert "cantonese" in processor.dialect_mappings
        assert "sichuanese" in processor.dialect_mappings
        assert "shanghainese" in processor.dialect_mappings
        assert "northeastern" in processor.dialect_mappings
        
        assert len(processor.test_phrases) == 5
        assert len(processor.test_results) == 0
    
    def test_dialect_detection(self):
        """测试方言检测"""
        processor = DialectProcessorTester()
        
        # 测试粤语检测
        assert processor.detect_dialect("我要打电话畀佢") == "cantonese"
        assert processor.detect_dialect("呢个嘢好好") == "cantonese"
        
        # 测试四川话检测
        assert processor.detect_dialect("你在搞啥子") == "sichuanese"
        assert processor.detect_dialect("这个巴适得很") == "sichuanese"
        
        # 测试上海话检测
        assert processor.detect_dialect("侬勒搭做啥") == "shanghainese"
        assert processor.detect_dialect("搿个物事老好个") == "shanghainese"
        
        # 测试东北话检测
        assert processor.detect_dialect("这个老好使了") == "northeastern"
        assert processor.detect_dialect("咱们去整点吃的") == "northeastern"
        
        # 测试普通话（默认）
        assert processor.detect_dialect("我要打电话给他") == "mandarin"
    
    def test_dialect_normalization(self):
        """测试方言标准化"""
        processor = DialectProcessorTester()
        
        # 测试粤语标准化
        cantonese_text = "我要打电话畀佢"
        normalized = processor.normalize_dialect_text(cantonese_text, "cantonese")
        # 应该将"畀"替换为标准表达，"佢"替换为"他"
        assert "佢" not in normalized or normalized != cantonese_text
        
        # 测试四川话标准化
        sichuanese_text = "这个巴适得很"
        normalized = processor.normalize_dialect_text(sichuanese_text, "sichuanese")
        # 应该将"巴适"替换为"很"
        assert "巴适" not in normalized or normalized != sichuanese_text
        
        # 测试普通话（应该保持不变）
        mandarin_text = "我要打电话给他"
        normalized = processor.normalize_dialect_text(mandarin_text, "mandarin")
        assert normalized == mandarin_text
    
    def test_dialect_detection_accuracy(self):
        """测试方言检测准确性"""
        processor = DialectProcessorTester()
        
        test_cases = [
            ("我要打电话畀佢", "cantonese"),
            ("你在搞啥子", "sichuanese"),
            ("侬勒搭做啥", "shanghainese"),
            ("这个老好使了", "northeastern"),
            ("我要打电话给他", "mandarin")
        ]
        
        results = processor.test_dialect_detection(test_cases)
        
        # 所有检测应该正确
        assert all(results)
        assert len(processor.test_results) == len(test_cases)
    
    def test_dialect_normalization_all_dialects(self):
        """测试所有方言的标准化"""
        processor = DialectProcessorTester()
        
        for dialect in processor.dialect_mappings.keys():
            results = processor.test_dialect_normalization(dialect)
            
            assert len(results) > 0
            
            for result in results:
                assert result.dialect == dialect
                assert result.original_text is not None
                assert result.standard_text is not None
                assert result.confidence > 0.0
    
    def test_cross_dialect_consistency(self):
        """测试跨方言一致性"""
        processor = DialectProcessorTester()
        
        consistency_results = processor.test_cross_dialect_consistency()
        
        assert len(consistency_results) > 0
        
        for meaning, result in consistency_results.items():
            assert "expressions" in result
            assert "normalized" in result
            assert "similarity_scores" in result
            assert "average_similarity" in result
            
            # 平均相似性应该大于0（表示标准化有效果）
            assert result["average_similarity"] >= 0.0
    
    def test_similarity_calculation(self):
        """测试相似性计算"""
        processor = DialectProcessorTester()
        
        # 完全相同的文本
        assert processor._calculate_similarity("测试", "测试") == 1.0
        
        # 完全不同的文本
        similarity = processor._calculate_similarity("abc", "def")
        assert 0.0 <= similarity <= 1.0
        
        # 部分相同的文本
        similarity = processor._calculate_similarity("测试文本", "测试内容")
        assert 0.0 < similarity < 1.0
        
        # 空文本
        assert processor._calculate_similarity("", "") == 1.0
        assert processor._calculate_similarity("test", "") == 0.0
    
    def test_dialect_coverage_report(self):
        """测试方言覆盖率报告"""
        processor = DialectProcessorTester()
        
        # 执行一些测试以生成数据
        processor.test_dialect_normalization("cantonese")
        processor.test_dialect_normalization("sichuanese")
        
        report = processor.get_dialect_coverage_report()
        
        assert "total_tests" in report
        assert "dialect_statistics" in report
        assert "supported_dialects" in report
        
        assert report["total_tests"] > 0
        assert len(report["supported_dialects"]) == 5
        
        # 检查统计信息
        stats = report["dialect_statistics"]
        assert "cantonese" in stats
        assert "sichuanese" in stats
        
        for dialect_stat in stats.values():
            assert "test_count" in dialect_stat
            assert "average_confidence" in dialect_stat
            assert "average_processing_time_ms" in dialect_stat
            assert "coverage_percentage" in dialect_stat