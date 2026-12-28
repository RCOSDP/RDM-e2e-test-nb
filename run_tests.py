#!/usr/bin/env python3
"""
Automated test runner for GRDM integration tests.
Based on 結合試験-実行.ipynb but runs only automated tests (run_notebook).
Manual tests (run_manual_notebook) are skipped.
"""

import os
import sys
import yaml
import argparse
import tempfile
import traceback
import subprocess
import shutil
from datetime import datetime
from pathlib import Path
import papermill as pm
from scripts.video_engine import execute_notebook
import nbformat


class TestRunner:
    def __init__(self, config_path, show_disk_usage=False, failed_result_path=None):
        self.config_path = config_path
        self.config = None
        self.work_dir = tempfile.mkdtemp()
        self.result_dir = None
        self.result_notebooks = []
        self.local_vars = {}
        self.show_disk_usage = show_disk_usage
        self.failed_result_path = failed_result_path
        
        # Default configuration values
        self.rdm_url = 'https://rdm.example.com/'
        self.admin_rdm_url = 'https://admin.rdm.example.com/'
        self.rdm_project_url_1 = 'https://rdm.example.com/tvuxd/'
        self.rdm_project_name_1 = 'test_login'
        self.rdm_project_url_2 = 'https://rdm.example.com/xwz59/'
        
        # Default test settings
        self.skip_failed_test = True
        self.transition_timeout = 60000
        self.skip_preview_check = False
        self.mfr_preview_enabled = False
        self.skip_130mb_upload = False
        self.skip_default_storage = False
        self.skip_metadata = False
        self.skip_admin = False
        self.skip_login = False
        self.enable_1gb_file_upload = False
        self.skip_autofill = False
        self.nextcloud_enabled = False
        self.googledrive_enabled = False
        self.binderhub_enabled = False
        self.binderhub_binderhub_url = None
        self.binderhub_use_default_server = False
        self.jupyterhub_username = None
        self.jupyterhub_password = None
        self.jupyterhub_enabled = False
        self.tljh_url = None
        self.tljh_username = None
        self.tljh_password = None
        self.weko_enabled = False
        self.mibyo_db_enabled = False
        # WEKO / JAIRO Cloud specific parameters
        self.weko_url = None
        self.weko_admin_email = None
        self.weko_admin_password = None
        self.weko_user_email = None
        self.weko_user_password = None
        self.weko_institution_name = None
        self.weko_index_name = None
        self.weko_index_name_ja = None
        self.weko_docker_compose_path = None
        self.sword_mapping_id = 30002
        self.mibyo_db_sword_mapping_id = 51000
        self.weko_test_mode = 'direct'
        self.ignore_https_errors = False
        # S3CompatSigV4 specific parameters
        self.s3compatsigv4_enabled = False
        self.s3compatsigv4_institutional_storage_enabled = False
        self.s3_institutional_storage_enabled = False
        # Workflow specific parameters
        self.workflow_enabled = False
        self.gateway_base_url = None
        # Wiki specific parameters
        self.wiki_enabled = False
        self.skip_wiki_collaboration = False
        # Institutional admin authorization test
        self.institutional_admin_authorization_enabled = False
        self.user_guid = None
        self.user_name = None
        self.registration_provider_name = None
        self.preprint_provider_name = None
        self.collection_provider_name = None
        # Institutional admin features test
        self.institutional_admin_features_enabled = False
        # Own/other-institution user GUIDs (shared by both institutional admin tests)
        self.institution_user_guid = None
        self.other_institution_user_guid = None
        # Member display specific parameters
        self.member_display_enabled = False
        # Workflow admin user parameters
        self.idp_name_integrated_admin = None
        self.idp_username_integrated_admin = None
        self.idp_password_integrated_admin = None
        self.idp_username_integrated_admin_2 = None
        self.idp_password_integrated_admin_2 = None
        self.integrated_admin_user_name = None
        self.idp_name_institutional_admin = None
        self.idp_username_institutional_admin = None
        self.idp_password_institutional_admin = None
        self.institution_id = None
        self.other_institution_id = None
        # Non-admin user parameters (for workflow executor, etc.)
        self.idp_name_non_admin = None
        self.idp_username_non_admin = None
        self.idp_password_non_admin = None
        # Other institution user parameters
        self.idp_name_other_institution = None
        self.idp_username_other_institution = None
        self.idp_password_other_institution = None
        self.workflow_batch_project_count = 50
        self.workflow_test_mode = None
        self.institution_name = None
        
        # Project limit dedicated user parameters
        self.idp_name_project_limit_1 = None
        self.idp_username_project_limit_1 = None
        self.idp_password_project_limit_1 = None
        self.institution_name_project_limit_1 = None
        self.idp_name_project_limit_2 = None
        self.idp_username_project_limit_2 = None
        self.idp_password_project_limit_2 = None
        
        # Mapcore group test parameters
        self.idp_username_3 = None
        self.idp_password_3 = None
        self.idp_username_4 = None
        self.idp_password_4 = None
        self.idp_username_5 = None
        self.idp_password_5 = None
        self.display_username_institutional_admin = None
        self.display_username_1 = None
        self.display_username_2 = None
        self.display_username_3 = None
        self.group_a = None
        self.group_b = None
        self.group_c = None
        self.group_d = None
        self.group_search = None
        self.group_note_text = None
        self.mapcore_group_enabled = False

        # Profile test parameters
        self.profile_idp_name_1 = None
        self.profile_idp_username_1 = None
        self.profile_idp_password_1 = None
        self.profile_enabled = False

        # Exclude notebooks
        self.exclude_notebooks = []
        
        # Storage configurations
        self.storages_oauth = [
            {'id': 'dropbox', 'name': 'Dropbox'},
            {'id': 'googledrive', 'name': 'Google Drive'},
            {'id': 'onedrive', 'name': 'OneDrive'},
            {'id': 'nextcloud', 'name': 'Nextcloud'},
        ]
        
        self.storages_s3 = [
            {'id': 's3', 'name': 'Amazon S3'},
            {'id': 's3compat', 'name': 'S3 Compatible Storage'},
        ]
        
    def load_config(self):
        """Load configuration from YAML file."""
        if not os.path.exists(self.config_path):
            print(f'Configuration file {self.config_path} not found.')
            sys.exit(1)
            
        with open(self.config_path) as f:
            self.config = yaml.load(f.read(), yaml.SafeLoader)
            
        # Load configuration values
        for key, value in self.config.items():
            setattr(self, key, value)
            
        # Validate required parameters
        required_params = [
            'idp_username_1', 'idp_password_1',
            'idp_username_2', 'idp_password_2',
        ]
        
        for param in required_params:
            if not hasattr(self, param) or getattr(self, param) is None:
                print(f'Error: Required parameter {param} is not set in configuration.')
                sys.exit(1)
                
    def make_result_dir(self):
        """Create result directory with timestamp."""
        run_id = datetime.now().strftime('%Y%m%d-%H%M%S')
        self.result_dir = f'result/result-{run_id}'
        os.makedirs(self.result_dir)
        return self.result_dir
        
    def run_notebook(self, base_notebook, optional_result_id=None, **optional_params):
        """Execute a notebook using papermill."""
        _, filename = os.path.split(base_notebook)
        
        # Check if notebook should be excluded
        if filename in self.exclude_notebooks:
            print(f'Skipping excluded notebook: {base_notebook}')
            return None
        
        result_id, _ = os.path.splitext(filename)
        if optional_result_id:
            result_id += optional_result_id
            
        result_notebook = os.path.join(self.result_dir, result_id + '.ipynb')
        result_path = os.path.join(self.result_dir, result_id)
        os.makedirs(result_path, exist_ok=True)
        
        # Base parameters
        params = dict(
            rdm_url=self.rdm_url,
            idp_name=getattr(self, 'idp_name_1', None),
            idp_username=getattr(self, 'idp_username_1', None),
            idp_password=getattr(self, 'idp_password_1', None),
            idp_name_1=getattr(self, 'idp_name_1', None),
            idp_username_1=getattr(self, 'idp_username_1', None),
            idp_password_1=getattr(self, 'idp_password_1', None),
            default_result_path=result_path,
            close_on_fail=True,
            transition_timeout=self.transition_timeout,
        )
        params.update(optional_params)
        
        print(f'Running notebook: {base_notebook}')
        print(f'  Result: {result_notebook}')
        
        # Show disk usage before test if enabled
        if self.show_disk_usage:
            subprocess.run(['df', '-h'])
        
        try:
            execute_notebook(
                base_notebook,
                result_notebook,
                parameters=params, skip_failed_test=self.skip_failed_test
            )
            print(f'  Status: SUCCESS')
        except pm.PapermillExecutionError:
            if not self.skip_failed_test:
                raise
            print(f'  Status: FAILED (continuing)')
            traceback.print_exc()
        
        # Show disk usage after test if enabled
        if self.show_disk_usage:
            subprocess.run(['df', '-h'])
            
        return result_notebook
        
    def run_login_tests(self):
        """Run login-related tests."""
        print('\n=== Login Tests ===')
        
        if self.skip_login:
            print('Skipping login tests (skip_login=true)')
            return
        
        if hasattr(self, 'idp_name_1') and self.idp_name_1:
            self.result_notebooks.append(
                self.run_notebook(
                    'テスト手順-未ログイン.ipynb',
                    rdm_project_url_1=self.rdm_project_url_1,
                    rdm_project_url_2=self.rdm_project_url_2,
                )
            )
            
            self.result_notebooks.append(
                self.run_notebook(
                    'テスト手順-ログイン.ipynb',
                    rdm_project_url_1=self.rdm_project_url_1,
                    rdm_project_name_1=self.rdm_project_name_1,
                    rdm_project_url_2=self.rdm_project_url_2,
                )
            )
        else:
            print('Skipping login tests (IdP not configured)')
            
    def run_storage_tests(self):
        """Run storage-related tests."""
        print('\n=== Storage Tests ===')
        if self.mfr_preview_enabled:
            self.result_notebooks.append(self.run_notebook(
                'テスト手順-ストレージ共通-ファイルプレビュー.ipynb',
                target_storage_name='NII Storage',
                delete_project=True,
            ))
        
        # Default storage test
        if not self.skip_default_storage:
            self.result_notebooks.append(self.run_notebook('テスト手順-ディスカッション.ipynb'))
            self.result_notebooks.append(
                self.run_notebook(
                    '取りまとめ-NIIストレージ.ipynb',
                    enable_1gb_file_upload=self.enable_1gb_file_upload,
                    skip_failed_test=self.skip_failed_test,
                    skip_preview_check=self.skip_preview_check,
                    too_large_file_upload_size=None,  # Disable large file test
                    exclude_notebooks=self.exclude_notebooks,
                )
            )
            
        # S3 storage tests
        rdm_project_prefixes = {}
        for storage_info in self.storages_s3:
            storage_id = storage_info['id']
            storage_name = storage_info['name']
            
            # Check if S3 credentials are configured
            access_key_1 = getattr(self, f'{storage_id}_access_key_1', None)
            if not access_key_1:
                print(f'Skipping {storage_name} (credentials not configured)')
                continue
                
            print(f'\nS3 storage test - {storage_name}')
            rdm_project_prefixes[storage_id] = 'TEST-{}-{}'.format(
                storage_id.upper(), 
                datetime.now().strftime('%Y%m%d-%H%M%S')
            )
            
            self.result_notebooks.append(
                self.run_notebook(
                    '取りまとめ-S3共通.ipynb',
                    optional_result_id=f'-{storage_name}',
                    s3_access_key_1=getattr(self, f'{storage_id}_access_key_1', None),
                    s3_secret_access_key_1=getattr(self, f'{storage_id}_secret_access_key_1', None),
                    s3_default_region_1=getattr(self, f'{storage_id}_default_region_1', None),
                    s3_test_bucket_name_1=getattr(self, f'{storage_id}_test_bucket_name_1', None),
                    s3_access_key_2=getattr(self, f'{storage_id}_access_key_2', None),
                    s3_secret_access_key_2=getattr(self, f'{storage_id}_secret_access_key_2', None),
                    s3_default_region_2=getattr(self, f'{storage_id}_default_region_2', None),
                    s3_test_bucket_name_2=getattr(self, f'{storage_id}_test_bucket_name_2', None),
                    rdm_project_prefix=rdm_project_prefixes[storage_id],
                    exclude_notebooks=self.exclude_notebooks,
                    target_storage_name=storage_name,
                    target_storage_id=storage_id,
                    enable_1gb_file_upload=self.enable_1gb_file_upload,
                    skip_failed_test=self.skip_failed_test,
                    skip_preview_check=self.skip_preview_check,
                    skip_130mb_upload=self.skip_130mb_upload,
                    s3compat_type_name_1=getattr(self, 's3compat_type_name_1', None) if storage_id == 's3compat' else None,
                    s3compat_type_name_2=getattr(self, 's3compat_type_name_2', None) if storage_id == 's3compat' else None,
                    skip_too_many_files_check=storage_info.get('skip_too_many_files_check', False),
                    check_multipart_upload=storage_info.get('check_multipart_upload', False),
                    s3_verification_ca_bundle=storage_info.get('s3_verification_ca_bundle'),
                )
            )
            
        if self.nextcloud_enabled:
            self.result_notebooks.append(
                self.run_notebook(
                    'テスト手順-WebDAVストレージ-アカウント設定.ipynb',
                    webdav_host=self.nextcloud_url,
                    webdav_username=self.nextcloud_username,
                    webdav_password=self.nextcloud_password,
                    webdav_folder='e2e',
                    rdm_project_name='TEST-NEXTCLOUD-{}'.format(
                        datetime.now().strftime('%Y%m%d-%H%M%S')
                    ),
                    skip_130mb_upload=self.skip_130mb_upload,
                    skip_preview_check=self.skip_preview_check,
                )
            )

        if self.googledrive_enabled:
            self.run_fake_google_drive_tests()

        # OAuth storage tests (require manual setup, so skip in automated tests)
        print('\nSkipping OAuth storage tests (require manual setup)')

    def run_fake_google_drive_tests(self):
        """Run the OAuth storage notebooks against FakeGoogleDrive, which can be authorized without a person."""
        storage_name = 'Google Drive'
        storage_id = 'googledrive'
        rdm_project_prefix = 'TEST-GOOGLEDRIVE-{}'.format(datetime.now().strftime('%Y%m%d-%H%M%S'))
        self.result_notebooks.append(
            self.run_notebook(
                'テスト手順-拡張ストレージ-アカウント設定.ipynb',
                optional_result_id=f'-{storage_name}',
                external_config_path=False,
                rdm_project_prefix=rdm_project_prefix,
                target_storage_name=storage_name,
                target_storage_id=storage_id,
                folder_1=self.googledrive_folder_1,
                folder_2=self.googledrive_folder_2,
                storage_oauth_account_1=self.googledrive_account_1,
                storage_oauth_account_2=self.googledrive_account_2,
                ignore_https_errors=True,
            )
        )
        self.result_notebooks.append(
            self.run_notebook(
                '取りまとめ-拡張ストレージ-共通試験.ipynb',
                optional_result_id=f'-{storage_name}',
                rdm_project_prefix=rdm_project_prefix,
                target_storage_name=storage_name,
                target_storage_id=storage_id,
                enable_1gb_file_upload=self.enable_1gb_file_upload,
                skip_130mb_upload=self.skip_130mb_upload,
                skip_failed_test=self.skip_failed_test,
                exclude_notebooks=self.exclude_notebooks,
            )
        )
        
    def run_s3compatsigv4_tests(self):
        """Run S3 Compatible Storage (SigV4) tests."""
        print('\n=== S3CompatSigV4 Tests ===')
        if not self.s3compatsigv4_enabled:
            print('Skipping S3CompatSigV4 tests (s3compatsigv4_enabled=false)')
            return

        access_key_1 = getattr(self, 's3compatsigv4_access_key_1', None)
        if not access_key_1:
            print('Skipping S3CompatSigV4 tests (credentials not configured)')
            return

        rdm_project_prefix = 'TEST-S3COMPATSIGV4-{}'.format(
            datetime.now().strftime('%Y%m%d-%H%M%S')
        )

        self.result_notebooks.append(
            self.run_notebook(
                '取りまとめ-S3CompatSigV4.ipynb',
                s3_access_key_1=access_key_1,
                s3_secret_access_key_1=getattr(self, 's3compatsigv4_secret_access_key_1', None),
                s3_endpoint_1=getattr(self, 's3compatsigv4_endpoint_1', None),
                s3_test_bucket_name_1=getattr(self, 's3compatsigv4_test_bucket_name_1', None),
                s3_access_key_2=getattr(self, 's3compatsigv4_access_key_2', None),
                s3_secret_access_key_2=getattr(self, 's3compatsigv4_secret_access_key_2', None),
                s3_endpoint_2=getattr(self, 's3compatsigv4_endpoint_2', None),
                s3_test_bucket_name_2=getattr(self, 's3compatsigv4_test_bucket_name_2', None),
                s3compat_type_name_1=getattr(self, 's3compatsigv4_type_name_1', None),
                s3compat_type_name_2=getattr(self, 's3compatsigv4_type_name_2', None),
                rdm_project_prefix=rdm_project_prefix,
                target_storage_name='S3 Compatible Storage (SigV4)',
                target_storage_id='s3compatsigv4',
                enable_1gb_file_upload=self.enable_1gb_file_upload,
                skip_failed_test=self.skip_failed_test,
                skip_preview_check=self.skip_preview_check,
                skip_130mb_upload=self.skip_130mb_upload,
                skip_too_many_files_check=True,
                exclude_notebooks=self.exclude_notebooks,
            )
        )

    def run_institutional_s3_tests(self):
        if self.s3_institutional_storage_enabled:
            params = {
                'storage_provider': 's3',
                's3_access_key': self.s3_access_key_1,
                's3_secret_key': self.s3_secret_access_key_1,
                's3_bucket': self.s3_test_bucket_name_1,
                'expected_s3_region': self.s3_default_region_1,
                'institutional_storage_name': 'Amazon S3 Storage',
                'member_idp_username': self.idp_username_non_admin,
                'member_idp_password': self.idp_password_non_admin,
                'skip_130mb_upload': self.skip_130mb_upload,
            }
        elif self.s3compatsigv4_institutional_storage_enabled:
            params = {
                'storage_provider': 's3compatsigv4',
                's3_endpoint_url': self.s3compatsigv4_inst_endpoint_url,
                's3_access_key': self.s3compatsigv4_inst_access_key,
                's3_secret_key': self.s3compatsigv4_inst_secret_key,
                's3_bucket': self.s3compatsigv4_inst_bucket,
            }
        else:
            return

        missing = [name for name, value in params.items() if value is None or value == '']
        if missing:
            raise ValueError('Missing institutional S3 test parameters: ' + ', '.join(missing))

        self.result_notebooks.append(
            self.run_notebook(
                '取りまとめ-機関ストレージ.ipynb',
                admin_rdm_url=self.admin_rdm_url,
                idp_name_1=self.idp_name_institutional_admin,
                idp_username_1=self.idp_username_institutional_admin,
                idp_password_1=self.idp_password_institutional_admin,
                target_organization=getattr(self, 'admin_target_organization', None),
                skip_failed_test=self.skip_failed_test,
                exclude_notebooks=self.exclude_notebooks,
                **params,
            )
        )

    def run_metadata_tests(self):
        """Run metadata addon tests."""
        print('\n=== Metadata Tests ===')
        
        if not self.skip_metadata:
            self.result_notebooks.append(
                self.run_notebook(
                    '取りまとめ-Metadataアドオン.ipynb',
                    idp_name_2=getattr(self, 'idp_name_2', None),
                    idp_username_2=getattr(self, 'idp_username_2', None),
                    idp_password_2=getattr(self, 'idp_password_2', None),
                    skip_failed_test=self.skip_failed_test,
                    skip_autofill=self.skip_autofill,
                    exclude_notebooks=self.exclude_notebooks,
                )
            )
            
    def run_admin_tests(self):
        """Run administrator function tests."""
        print('\n=== Admin Tests ===')
        
        if not self.skip_admin:
            self.result_notebooks.append(
                self.run_notebook(
                    '取りまとめ-管理者機能.ipynb',
                    admin_rdm_url=self.admin_rdm_url,
                    idp_name_2=getattr(self, 'idp_name_2', None),
                    idp_username_2=getattr(self, 'idp_username_2', None),
                    idp_password_2=getattr(self, 'idp_password_2', None),
                    skip_failed_test=self.skip_failed_test,
                    search_node_id=getattr(self, 'admin_search_node_id', None),
                    search_node_title=getattr(self, 'admin_search_node_title', None),
                    search_user_name=getattr(self, 'admin_search_user_name', None),
                    search_user_by_id=getattr(self, 'admin_search_user_by_id', None),
                    search_user_by_name=getattr(self, 'admin_search_user_by_name', None),
                    search_user_by_email=getattr(self, 'admin_search_user_by_email', None),
                    search_registration_id=getattr(self, 'admin_search_registration_id', None),
                    search_registration_title=getattr(self, 'admin_search_registration_title', None),
                    announcement_title=getattr(self, 'admin_announcement_title', None),
                    announcement_body=getattr(self, 'admin_announcement_body', None),
                    target_organization=getattr(self, 'admin_target_organization', None),
                    timestamp_project_name=getattr(self, 'admin_timestamp_project_name', None),
                    timestamp_start_date=getattr(self, 'admin_timestamp_start_date', None),
                    timestamp_end_date=getattr(self, 'admin_timestamp_end_date', None),
                    timestamp_user=getattr(self, 'admin_timestamp_user', None),
                    quota_user_id=getattr(self, 'admin_quota_user_id', None),
                    entitlement_text=getattr(self, 'admin_entitlement_text', None),
                    exclude_notebooks=self.exclude_notebooks,
                )
            )
            
    def run_project_limit_tests(self):
        """Run project limit number tests."""
        print('\n=== Project Limit Tests ===')

        if not self.skip_admin:
            self.result_notebooks.append(
                self.run_notebook(
                    '取りまとめ-管理者機能-プロジェクト制限数.ipynb',
                    admin_rdm_url=self.admin_rdm_url,
                    idp_name_project_limit_1=getattr(self, 'idp_name_project_limit_1', None),
                    idp_username_project_limit_1=getattr(self, 'idp_username_project_limit_1', None),
                    idp_password_project_limit_1=getattr(self, 'idp_password_project_limit_1', None),
                    institution_name_project_limit_1=getattr(self, 'institution_name_project_limit_1', None),
                    idp_name_project_limit_2=getattr(self, 'idp_name_project_limit_2', None),
                    idp_username_project_limit_2=getattr(self, 'idp_username_project_limit_2', None),
                    idp_password_project_limit_2=getattr(self, 'idp_password_project_limit_2', None),
                    idp_name_integrated_admin=getattr(self, 'idp_name_integrated_admin', None),
                    idp_username_integrated_admin=getattr(self, 'idp_username_integrated_admin', None),
                    idp_password_integrated_admin=getattr(self, 'idp_password_integrated_admin', None),
                    skip_failed_test=self.skip_failed_test,
                    exclude_notebooks=self.exclude_notebooks,
                )
            )

    def run_jupyterhub_tests(self):
        """Run BinderHub/TLJH related tests."""
        print('\n=== JupyterHub Tests ===')
        if not self.jupyterhub_enabled:
            print('Skipping JupyterHub tests (jupyterhub_enabled=false)')
            return

        missing_params = [
            name for name in ['tljh_url', 'tljh_username', 'tljh_password']
            if not getattr(self, name, None)
        ]
        if missing_params:
            print(
                'Error: Missing TLJH parameters: ' + ', '.join(missing_params)
            )
            sys.exit(1)

        self.result_notebooks.append(
            self.run_notebook(
                '取りまとめ-BinderHubアドオン.ipynb',
                tljh_url=self.tljh_url,
                tljh_username=self.tljh_username,
                tljh_password=self.tljh_password,
                skip_failed_test=self.skip_failed_test,
                exclude_notebooks=self.exclude_notebooks,
            )
        )

    def run_binderhub_tests(self):
        """Run the same OAuth BinderHub notebooks used for interactive acceptance tests."""
        if not self.binderhub_enabled:
            return
        if not all((self.binderhub_binderhub_url, self.jupyterhub_username, self.jupyterhub_password)):
            raise ValueError('BinderHub URL, JupyterHub username and password are required')
        self.result_notebooks.append(self.run_notebook(
            '取りまとめ-BinderHub-BinderHubアドオン.ipynb',
            binderhub_binderhub_url=self.binderhub_binderhub_url,
            binderhub_use_default_server=self.binderhub_use_default_server,
            binderhub_auth_mode='jupyterhub',
            jupyterhub_username=self.jupyterhub_username,
            jupyterhub_password=self.jupyterhub_password,
            skip_failed_test=self.skip_failed_test,
            exclude_notebooks=self.exclude_notebooks,
        ))

    def run_weko_tests(self):
        """Run WEKO addon tests."""
        print('\n=== WEKO Tests ===')
        if not self.weko_enabled:
            print('Skipping WEKO tests (weko_enabled=false)')
            return

        missing_params = [
            name for name in [
                'weko_url', 'weko_admin_email', 'weko_admin_password',
                'weko_user_email', 'weko_user_password',
                'weko_institution_name', 'weko_index_name', 'weko_index_name_ja',
                'weko_docker_compose_path'
            ]
            if not getattr(self, name, None)
        ]
        if missing_params:
            print('Error: Missing WEKO parameters: ' + ', '.join(missing_params))
            sys.exit(1)

        self.result_notebooks.append(
            self.run_notebook(
                '取りまとめ-WEKOアドオン.ipynb',
                admin_rdm_url=self.admin_rdm_url,
                weko_url=self.weko_url,
                weko_admin_email=self.weko_admin_email,
                weko_admin_password=self.weko_admin_password,
                weko_user_email=self.weko_user_email,
                weko_user_password=self.weko_user_password,
                weko_institution_name=self.weko_institution_name,
                weko_index_name=self.weko_index_name,
                weko_index_name_ja=self.weko_index_name_ja,
                weko_docker_compose_path=self.weko_docker_compose_path,
                sword_mapping_id=self.sword_mapping_id,
                weko_test_mode=self.weko_test_mode,
                ignore_https_errors=self.ignore_https_errors,
                idp_name_2=getattr(self, 'idp_name_2', None),
                idp_username_2=getattr(self, 'idp_username_2', None),
                idp_password_2=getattr(self, 'idp_password_2', None),
                skip_failed_test=self.skip_failed_test,
                exclude_notebooks=self.exclude_notebooks,
            )
        )

    def run_mibyo_db_tests(self):
        """Run Mibyo DB tests."""
        print('\n=== Mibyo DB Tests ===')
        if not self.mibyo_db_enabled:
            print('Skipping Mibyo DB tests (mibyo_db_enabled=false)')
            return

        missing_params = [
            name for name in [
                'weko_url', 'weko_admin_email', 'weko_admin_password',
                'weko_index_name', 'weko_docker_compose_path'
            ]
            if not getattr(self, name, None)
        ]
        if missing_params:
            print('Error: Missing Mibyo DB parameters: ' + ', '.join(missing_params))
            sys.exit(1)

        self.result_notebooks.append(
            self.run_notebook(
                'テスト手順-Metadataアドオン-未病データベース.ipynb',
                admin_rdm_url=self.admin_rdm_url,
                myproject_url=self.rdm_url + 'myprojects/',
                idp_name_institutional_admin=self.idp_name_institutional_admin,
                idp_username_institutional_admin=self.idp_username_institutional_admin,
                idp_password_institutional_admin=self.idp_password_institutional_admin,
                weko_url=self.weko_url,
                weko_admin_email=self.weko_admin_email,
                weko_admin_password=self.weko_admin_password,
                weko_index_name=self.weko_index_name,
                weko_docker_compose_path=self.weko_docker_compose_path,
                sword_mapping_id=self.mibyo_db_sword_mapping_id,
                ignore_https_errors=self.ignore_https_errors,
            )
        )

    def run_workflow_tests(self):
        """Run Workflow addon tests."""
        print('\n=== Workflow Tests ===')
        if not self.workflow_enabled:
            print('Skipping Workflow tests (workflow_enabled=false)')
            return

        missing_params = [
            name for name in [
                'gateway_base_url',
                'idp_name_integrated_admin',
                'idp_username_integrated_admin',
                'idp_password_integrated_admin',
                'idp_name_institutional_admin',
                'idp_username_institutional_admin',
                'idp_password_institutional_admin',
                'idp_name_non_admin',
                'idp_username_non_admin',
                'idp_password_non_admin',
                'idp_name_other_institution',
                'idp_username_other_institution',
                'idp_password_other_institution',
                'institution_name',
                'workflow_test_mode',
            ]
            if not getattr(self, name, None)
        ]
        if missing_params:
            print('Error: Missing Workflow parameters: ' + ', '.join(missing_params))
            sys.exit(1)

        self.result_notebooks.append(
            self.run_notebook(
                '取りまとめ-Workflowアドオン.ipynb',
                admin_rdm_url=self.admin_rdm_url,
                gateway_base_url=self.gateway_base_url,
                idp_name_integrated_admin=self.idp_name_integrated_admin,
                idp_username_integrated_admin=self.idp_username_integrated_admin,
                idp_password_integrated_admin=self.idp_password_integrated_admin,
                idp_name_institutional_admin=self.idp_name_institutional_admin,
                idp_username_institutional_admin=self.idp_username_institutional_admin,
                idp_password_institutional_admin=self.idp_password_institutional_admin,
                idp_name_executor=self.idp_name_non_admin,
                idp_username_executor=self.idp_username_non_admin,
                idp_password_executor=self.idp_password_non_admin,
                idp_name_other_institution=self.idp_name_other_institution,
                idp_username_other_institution=self.idp_username_other_institution,
                idp_password_other_institution=self.idp_password_other_institution,
                batch_project_count=self.workflow_batch_project_count,
                institution_name=self.institution_name,
                workflow_test_mode=self.workflow_test_mode,
                skip_failed_test=self.skip_failed_test,
                exclude_notebooks=self.exclude_notebooks,
            )
        )
        
    def run_wiki_tests(self):
        """Run wiki tests."""
        print('\n=== Wiki Tests ===')
        if not self.wiki_enabled:
            print('Skipping Wiki tests (wiki_enabled=false)')
            return

        self.result_notebooks.append(
            self.run_notebook(
                '取りまとめ-Wiki操作.ipynb',
                skip_wiki_collaboration=self.skip_wiki_collaboration,
                skip_failed_test=self.skip_failed_test,
                exclude_notebooks=self.exclude_notebooks,
            )
        )

    def run_member_display_tests(self):
        """Run member display (contributors screen) tests."""
        print('\n=== Member Display Tests ===')
        if not self.member_display_enabled:
            print('Skipping Member Display tests (member_display_enabled=false)')
            return

        self.result_notebooks.append(
            self.run_notebook(
                'テスト手順-画面表示-メンバー表示機能.ipynb',
                idp_user_display_name_1=getattr(self, 'idp_user_display_name_1', None),
                idp_name_2=getattr(self, 'idp_name_2', None),
                idp_username_2=getattr(self, 'idp_username_2', None),
                idp_user_display_name_2=getattr(self, 'idp_user_display_name_2', None),
                idp_password_2=getattr(self, 'idp_password_2', None),
            )
        )
            

    def run_mapcore_group_tests(self):
        """Run Mapcore group tests."""
        print('\n=== Mapcore group Tests ===')

        if not self.mapcore_group_enabled:
            print('Skipping Mapcore group tests (mapcore_group_enabled=false)')
            return

        self.result_notebooks.append(
            self.run_notebook(
                '取りまとめ-グループ.ipynb',
                admin_rdm_url=self.admin_rdm_url,
                idp_username_institutional_admin=self.idp_username_institutional_admin,
                idp_password_institutional_admin=self.idp_password_institutional_admin,
                idp_username_1=self.idp_username_1,
                idp_password_1=self.idp_password_1,
                idp_username_2=self.idp_username_2,
                idp_password_2=self.idp_password_2,
                idp_username_3=self.idp_username_3,
                idp_password_3=self.idp_password_3,
                idp_username_4=self.idp_username_4,
                idp_password_4=self.idp_password_4,
                idp_username_5=self.idp_username_5,
                idp_password_5=self.idp_password_5,
                display_username_institutional_admin=self.display_username_institutional_admin,
                display_username_1=self.display_username_1,
                display_username_2=self.display_username_2,
                display_username_3=self.display_username_3,
                group_a=self.group_a,
                group_b=self.group_b,
                group_c=self.group_c,
                group_d=self.group_d,
                group_search=self.group_search,
                group_note_text=self.group_note_text,
                skip_failed_test=self.skip_failed_test,
                exclude_notebooks=self.exclude_notebooks,
            )
        )
        
    def run_institutional_admin_authorization_tests(self):
        """Run institutional admin authorization tests."""
        print('\n=== Institutional Admin Authorization Tests ===')

        if not self.institutional_admin_authorization_enabled:
            print('Skipping institutional admin authorization tests (institutional_admin_authorization_enabled=false)')
            return

        missing_params = [
            name for name in [
                'idp_name_integrated_admin',
                'idp_username_integrated_admin',
                'idp_password_integrated_admin',
                'idp_username_integrated_admin_2',
                'idp_password_integrated_admin_2',
                'integrated_admin_user_name',
                'idp_name_institutional_admin',
                'idp_username_institutional_admin',
                'idp_password_institutional_admin',
                'user_guid',
                'user_name',
                'registration_provider_name',
                'preprint_provider_name',
                'collection_provider_name',
                'institution_id',
                'other_institution_id',
                'institution_name',
                'institution_user_guid',
                'other_institution_user_guid',
            ]
            if not getattr(self, name, None)
        ]
        if missing_params:
            print('Error: Missing institutional admin authorization parameters: ' + ', '.join(missing_params))
            sys.exit(1)

        self.result_notebooks.append(
            self.run_notebook(
                '取りまとめ-管理者機能-機関管理者の適切な権限.ipynb',
                admin_rdm_url=self.admin_rdm_url,
                idp_name_integrated_admin=self.idp_name_integrated_admin,
                idp_username_integrated_admin=self.idp_username_integrated_admin,
                idp_password_integrated_admin=self.idp_password_integrated_admin,
                idp_username_integrated_admin_2=self.idp_username_integrated_admin_2,
                idp_password_integrated_admin_2=self.idp_password_integrated_admin_2,
                integrated_admin_user_name=self.integrated_admin_user_name,
                idp_name_institutional_admin=self.idp_name_institutional_admin,
                idp_username_institutional_admin=self.idp_username_institutional_admin,
                idp_password_institutional_admin=self.idp_password_institutional_admin,
                user_guid=self.user_guid,
                user_name=self.user_name,
                registration_provider_name=self.registration_provider_name,
                preprint_provider_name=self.preprint_provider_name,
                collection_provider_name=self.collection_provider_name,
                institution_id=self.institution_id,
                institution_name=self.institution_name,
                other_institution_id=self.other_institution_id,
                institution_user_guid=self.institution_user_guid,
                other_institution_user_guid=self.other_institution_user_guid,
                skip_failed_test=self.skip_failed_test,
                exclude_notebooks=self.exclude_notebooks,
            )
        )

    def run_institutional_admin_features_tests(self):
        """Run tests for admin features that institutional admins use for their own institution."""
        print('\n=== Institutional Admin Features Tests ===')

        if not self.institutional_admin_features_enabled:
            print('Skipping institutional admin features tests (institutional_admin_features_enabled=false)')
            return

        missing_params = [
            name for name in [
                'idp_name_institutional_admin',
                'idp_username_institutional_admin',
                'idp_password_institutional_admin',
                'institution_name',
                'institution_user_guid',
                'other_institution_user_guid',
            ]
            if not getattr(self, name, None)
        ]
        if missing_params:
            print('Error: Missing institutional admin features parameters: ' + ', '.join(missing_params))
            sys.exit(1)

        self.result_notebooks.append(
            self.run_notebook(
                '取りまとめ-管理者機能-機関管理者向け機能.ipynb',
                admin_rdm_url=self.admin_rdm_url,
                idp_name_institutional_admin=self.idp_name_institutional_admin,
                idp_username_institutional_admin=self.idp_username_institutional_admin,
                idp_password_institutional_admin=self.idp_password_institutional_admin,
                institution_name=self.institution_name,
                institution_user_guid=self.institution_user_guid,
                other_institution_user_guid=self.other_institution_user_guid,
                skip_failed_test=self.skip_failed_test,
                exclude_notebooks=self.exclude_notebooks,
            )
        )
        
    def run_profile_tests(self):
        """Run profile screen tests."""
        print('\n=== Profile Tests ===')
        if not self.profile_enabled:
            print('Skipping Profile tests (profile_enabled=false)')
            return
        
        missing_params = [name for name in ['profile_idp_name_1', 'profile_idp_username_1', 'profile_idp_password_1'] if not getattr(self, name, None)]
        if missing_params:
            print('Error: Missing Profile parameters: ' + ', '.join(missing_params))
            sys.exit(1)

        self.result_notebooks.append(
            self.run_notebook(
                'テスト手順-プロフィール.ipynb',
                idp_name_1=self.profile_idp_name_1,
                idp_username_1=self.profile_idp_username_1,
                idp_password_1=self.profile_idp_password_1,
            )
        )

    def check_notebook_errors(self, notebook_path):
        """Check a notebook and all its sub-notebooks recursively for execution errors."""
        all_errors = []
        
        # Check the notebook itself
        with open(notebook_path, 'r') as f:
            nb = nbformat.read(f, as_version=nbformat.NO_CONVERT)
        
        for i, cell in enumerate(nb.cells):
            if cell.cell_type != 'code' or 'outputs' not in cell:
                continue
                
            for output in cell.outputs:
                if output.get('output_type') != 'error':
                    continue
                    
                all_errors.append({
                    'notebook': notebook_path,
                    'cell': i,
                    'ename': output.get('ename', 'Unknown'),
                    'evalue': output.get('evalue', 'Unknown error'),
                    'traceback': output.get('traceback', [])
                })
        
        video_warning = Path(notebook_path).with_suffix('') / 'report-video-error.txt'
        if video_warning.exists():
            all_errors.append({'notebook': notebook_path, 'cell': None, 'evalue': video_warning.read_text()})

        # Check notebooks/ subdirectory recursively
        base_path = os.path.splitext(notebook_path)[0]
        notebooks_dir = os.path.join(base_path, 'notebooks')
        
        if not os.path.exists(notebooks_dir) or not os.path.isdir(notebooks_dir):
            return all_errors
        
        for sub_notebook in os.listdir(notebooks_dir):
            if not sub_notebook.endswith('.ipynb'):
                continue
                
            sub_notebook_path = os.path.join(notebooks_dir, sub_notebook)
            # Recursively check this sub-notebook and its children
            all_errors.extend(self.check_notebook_errors(sub_notebook_path))
        
        return all_errors
    
    def extract_failed_notebooks(self):
        """Extract and copy failed notebooks to a separate directory."""
        if self.failed_result_path is None:
            return 0
        
        os.makedirs(self.failed_result_path, exist_ok=True)
        
        failed_count = 0
        
        # Check all executed notebooks
        for notebook_path in self.result_notebooks:
            # Skip None entries
            if notebook_path is None:
                continue
            
            # Check notebook for errors
            notebook_errors = self.check_notebook_errors(notebook_path)
            
            if notebook_errors:
                # Get the base path without extension
                base_path = os.path.splitext(notebook_path)[0]
                notebook_name = os.path.basename(notebook_path)
                
                # Copy the notebook file
                rel_path = os.path.relpath(notebook_path, os.path.dirname(self.result_dir))
                dest_path = os.path.join(self.failed_result_path, rel_path)
                os.makedirs(os.path.dirname(dest_path), exist_ok=True)
                shutil.copy2(notebook_path, dest_path)
                print(f'  Copied failed notebook: {notebook_name}')
                
                # Copy the associated directory if it exists
                if os.path.exists(base_path) and os.path.isdir(base_path):
                    rel_dir_path = os.path.relpath(base_path, os.path.dirname(self.result_dir))
                    dest_dir_path = os.path.join(self.failed_result_path, rel_dir_path)
                    shutil.copytree(base_path, dest_dir_path, dirs_exist_ok=True)
                    print(f'  Copied associated directory: {os.path.basename(base_path)}/')
                
                failed_count += 1
        
        if failed_count > 0:
            print(f'\nExtracted {failed_count} failed notebook(s) to: {self.failed_result_path}')
        else:
            print('\nNo failed notebooks found')
        
        return failed_count
    
    def run_all_tests(self):
        """Run all configured tests."""
        print(f'Starting test run at {datetime.now()}')
        print(f'Configuration: {self.config_path}')
        print(f'Result directory: {self.result_dir}')
        
        self.run_login_tests()
        self.run_storage_tests()
        self.run_s3compatsigv4_tests()
        self.run_institutional_s3_tests()
        self.run_metadata_tests()
        self.run_admin_tests()
        self.run_project_limit_tests()
        self.run_jupyterhub_tests()
        self.run_binderhub_tests()
        self.run_weko_tests()
        self.run_mibyo_db_tests()
        self.run_workflow_tests()
        self.run_mapcore_group_tests()
        self.run_wiki_tests()
        self.run_institutional_admin_authorization_tests()
        self.run_institutional_admin_features_tests()
        self.run_member_display_tests()
        self.run_profile_tests()

        result_notebooks = [result_notebook for result_notebook in self.result_notebooks if result_notebook is not None]
        
        print(f'\nTest run completed at {datetime.now()}')
        print(f'Total notebooks executed: {len(result_notebooks)}')
        print(f'Results saved to: {self.result_dir}')
        
        # Extract failed notebooks for easier debugging
        self.extract_failed_notebooks()
        
        # Check for errors in executed notebooks
        if self.skip_failed_test:
            all_errors = []
            
            for notebook_path in result_notebooks:
                # Check notebook and all its sub-notebooks for errors
                notebook_errors = self.check_notebook_errors(notebook_path)
                if notebook_errors:
                    all_errors.extend(notebook_errors)
            
            if all_errors:
                # Group errors by notebook
                notebooks_with_errors = {}
                for error in all_errors:
                    notebook = error['notebook']
                    if notebook not in notebooks_with_errors:
                        notebooks_with_errors[notebook] = []
                    notebooks_with_errors[notebook].append(error)
                
                error_msg = f"\nERROR: {len(notebooks_with_errors)} notebook(s) failed with errors:\n"
                for notebook_path, errors in notebooks_with_errors.items():
                    # Show relative path from result directory
                    rel_path = os.path.relpath(notebook_path, os.path.dirname(self.result_dir))
                    error_msg += f"\n{rel_path}:\n"
                    step_errors = [error for error in errors if error['cell'] is not None]
                    for error in step_errors[:3]:
                        error_msg += f"  - Cell {error['cell']}: {error['ename']}: {error['evalue']}\n"
                    if len(step_errors) > 3:
                        error_msg += f"  ... and {len(step_errors) - 3} more error(s)\n"
                    for error in errors:
                        if error['cell'] is None:
                            error_msg += f"  - {error['evalue']}\n"
                
                print(error_msg, file=sys.stderr)
                raise RuntimeError(f"{len(notebooks_with_errors)} notebook(s) failed")
        
        return result_notebooks


def main():
    parser = argparse.ArgumentParser(
        description='Run GRDM integration tests automatically'
    )
    parser.add_argument(
        'config',
        help='Path to configuration YAML file'
    )
    parser.add_argument(
        '--show-disk-usage',
        action='store_true',
        help='Show disk usage before and after each test'
    )
    parser.add_argument(
        '--failed-result-path',
        help='Path to directory where failed notebooks will be copied (if not specified, failed notebooks are not extracted)'
    )
    
    args = parser.parse_args()
    
    # Create and run tests
    runner = TestRunner(args.config, show_disk_usage=args.show_disk_usage, failed_result_path=args.failed_result_path)
    runner.load_config()
    runner.make_result_dir()
    
    try:
        runner.run_all_tests()
    except KeyboardInterrupt:
        print('\nTest run interrupted by user')
        sys.exit(1)
    except Exception as e:
        print(f'\nTest run failed with error: {e}')
        traceback.print_exc()
        sys.exit(1)


if __name__ == '__main__':
    main()
