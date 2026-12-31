"""
PrefixTreeSeqClassifier: groups delimited strings (such as feature column
names) into categories by their leading tokens.

The categories come from a PrefixTree: a list of prefixes like
"victim_person" or "dates_start" (DEFAULT_PREFIXES from config.constants
unless others are given), turned into a tree of SeqClass nodes. add_string()
splits a string on the delimiter ("_" by default), walks down the matching
branch as far as the tokens match, and records the string at every node it
passes, relative to that node. Tokens that match no prefix stop the walk, so a
string that matches nothing is recorded only at the root. remove_string()
undoes add_string(), and get_seqs_in_seqclass() returns the strings filed
under a given prefix.

Used in vectorize_json.ipynb to count how many vectorized feature columns fall
into each category (offense, dates, victim, suspect, ...) and how many fall
into none ("Other"). add_string() does not skip duplicates, so add each string
once.
"""
from typing import List

from ...utils.PrefixTree import PrefixTree
from .SeqClass import SeqClass, Sequence

from ...config.constants import DEFAULT_PREFIXES

class PrefixTreeSeqClassifier:
    
    def __init__(self,
            prefixes: List[str]|None=None,
            delim:str='_',
            prefix_tree:PrefixTree|None=None
        ) -> None:
        if prefixes:
            tree = PrefixTree(prefixes, delim)
        elif prefix_tree is not None:
            tree = prefix_tree
        else:
            tree = DEFAULT_PREFIXES
        self.seq_class_tree = self._to_str_category(tree.prefixes)
        self.delim = delim


    def _to_str_category(self, branch: dict) -> SeqClass:
        """
        Convert a branch of the prefix tree to a list of categories
        """
        return SeqClass(
            items=list(),
            children={
                key: self._to_str_category(value)
                for key, value in branch.items()
            }
        )


    def _get_seqclass(self, category: SeqClass, seq: Sequence) -> SeqClass:
        if len(seq) == 0:
            return category
        
        child = category.children.get(seq[0], None)
        if child is None:
            return category
        
        return self._get_seqclass(child, seq[1:])
    

    def get_seqs_in_seqclass(self, seq: Sequence|str) -> List[str]:
        if isinstance(seq, str):
            seq = seq.split(self.delim)
        return self._get_seqclass(self.seq_class_tree, seq).items


    def _add_sequence(self, category: SeqClass, seq: Sequence) -> SeqClass:
        """
        Add a Sequence to a class of sequences
        store the delimeter-separated sequence in each parent class as well
        """
        if len(seq) == 0:
            # The sequence ended exactly on this class (e.g. "crime_against"
            # matching the "crime_against" prefix): keep the class as it is
            return category
        key = self.delim.join(seq)
        category.items.append(key)
        if seq[0] in category.children:
          category.children[seq[0]] = self._add_sequence(category.children[seq[0]], seq[1:])
        return category


    def add_string(self, string: str) -> None:
        split_string = string.split(self.delim)
        self.seq_class_tree = self._add_sequence(
            self.seq_class_tree,
            split_string
        )


    def _remove_sequence(self, category: SeqClass, seq: Sequence) -> SeqClass:
        """
        Remove a Sequence to a class
        """
        if len(seq) == 0:
            # The sequence ended exactly on this class: nothing left to remove
            return category
        key = self.delim.join(seq)
        # remove the key from the current category's sequences, if possible
        if key in category.items:
          category.items.remove(key)
        # remove the key from the current category's children if the first key is available
        if seq[0] in category.children:
            category.children[seq[0]] = self._remove_sequence(category.children[seq[0]], seq[1:])
        return category
    
    
    def remove_string(self, string: str) -> None:
        split_string = string.split(self.delim)
        self.seq_class_tree = self._remove_sequence(
            self.seq_class_tree,
            split_string
        )