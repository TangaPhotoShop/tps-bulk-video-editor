"""Disposable three-copy pilot checks; never uses real cards, credentials or services."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent/'tests'))
from test_three_copy import ThreeTests
for method in ['test_two_retained_local_copies_sample_never_sent_card_kept','test_replacement_same_names_preserves_original_no_retained_temp','test_crash_after_old_rename_recover_restores_bytes','test_dropbox_upload_reads_original_bytes_after_working_replacement']:
    case=ThreeTests(method);result=case.run()
    if not result.wasSuccessful():raise AssertionError(str(result.errors)+str(result.failures))
print('THREE COPY safety smoke PASS: two retained local copies, same-name replacement, restart rollback, cloud reads originals, SD retained.')
