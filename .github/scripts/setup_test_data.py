import os
from django.utils import timezone
from framework.auth import Auth
from osf.models import OSFUser, UserExtendedData, Node, Institution, CollectionProvider, Collection, RegistrationProvider, RegistrationSchema, PreprintProvider, Preprint
from osf.models.registrations import DraftRegistration
from website import settings
from addons.osfstorage.models import Region

WIKI_ENABLED = os.environ.get('WIKI_ENABLED', 'false').lower() == 'true'
INSTITUTIONAL_ADMIN_AUTHORIZATION_ENABLED = os.environ.get('INSTITUTIONAL_ADMIN_AUTHORIZATION_ENABLED', 'false').lower() == 'true'
INSTITUTIONAL_ADMIN_FEATURES_ENABLED = os.environ.get('INSTITUTIONAL_ADMIN_FEATURES_ENABLED', 'false').lower() == 'true'
MAPCORE_GROUP_ENABLED = os.environ.get('MAPCORE_GROUP_ENABLED', 'false').lower() == 'true'
SHIBBOLETH_ENABLED = os.environ.get('SHIBBOLETH_ENABLED', 'false').lower() == 'true'

INSTITUTION_NAME = 'Virginia Tech [Test]'

test_users = [
    {
        'username': 'testuser1@example.com',
        'fullname': 'Test User 1',
        'given_name': 'Test',
        'family_name': 'User 1',
        'given_name_ja': 'テスト',
        'family_name_ja': 'ユーザー1',
        'password': 'testpass123',
        'is_superuser': True,
    },
    {
        'username': 'testuser2@example.com',
        'fullname': 'Test User 2',
        'given_name': 'Test',
        'family_name': 'User 2',
        'given_name_ja': 'テスト',
        'family_name_ja': 'ユーザー2',
        'password': 'testpass456',
    },
    {
        'username': 'teststaff@example.com',
        'fullname': 'Test Staff',
        'given_name': 'Test',
        'family_name': 'Staff',
        'given_name_ja': 'テスト',
        'family_name_ja': 'スタッフ',
        'password': 'testpass789',
        'is_staff': True,
    },
    {
        'username': 'testuser3@example.com',
        'fullname': 'Test User 3',
        'given_name': 'Test',
        'family_name': 'User 3',
        'given_name_ja': 'テスト',
        'family_name_ja': 'ユーザー3',
        'password': 'testpass321',
        'institution': 'Massachusetts Institute of Technology [Test]',
    },
    {
        'username': 'testuser4@example.com',
        'fullname': 'Test User 4',
        'given_name': 'Test',
        'family_name': 'User 4',
        'given_name_ja': 'テスト',
        'family_name_ja': 'ユーザー4',
        'password': 'testpass654',
        'institution': 'Massachusetts Institute of Technology [Test]',
        'skip_project': True,  # Dedicated user for project limit tests; no pre-created project
    },
    {
        'username': 'testuser5@example.com',
        'fullname': 'Test User 5',
        'given_name': 'Test',
        'family_name': 'User 5',
        'given_name_ja': 'テスト',
        'family_name_ja': 'ユーザー5',
        'password': 'testpass987',
        'institution': 'Massachusetts Institute of Technology [Test]',
        'skip_project': True,  # Dedicated user for project limit tests; no pre-created project
    },
    {
        'username': 'testuser6@example.com',
        'fullname': 'Test User 6',
        'given_name': 'Test',
        'family_name': 'User 6',
        'given_name_ja': 'テスト',
        'family_name_ja': 'ユーザー6',
        'password': 'testpass666',
        'skip_project': True,
    },
    {
        'username': 'testuser7@example.com',
        'fullname': 'Test User 7',
        'given_name': 'Test',
        'family_name': 'User 7',
        'given_name_ja': 'テスト',
        'family_name_ja': 'ユーザー7',
        'password': 'testpass123',
        'is_superuser': True,
        'skip_project': True,
    },
    {
        'username': 'testuser8@example.com', # Create user for test user profile
        'fullname': 'name_ierae07',
        'given_name': 'ierae07',
        'family_name': 'GakuNin',
        'given_name_ja': 'ierae07',
        'family_name_ja': '学認',
        'password': 'testpass888',
        'skip_project': True,
        'jobs': [{
            'institution': 'テスト所属（英語）',
            'department': None,
            'institution_ja': 'テスト所属',
            'department_ja': None,
            'title': None,
            'startMonth': None,
            'startYear': None,
            'endMonth': None,
            'endYear': None,
            'ongoing': None,
        }],
        'schools': [{
            'institution': 'テスト所属',
            'department': 'テスト部局',
            'institution_ja': None,
            'department_ja': None,
            'degree': None,
            'startMonth': None,
            'startYear': None,
            'endMonth': None,
            'endYear': None,
            'ongoing': None,
        }],
        'idp_attr': {
            'organization_name': 'テスト ひらがな 大学',
            'organization_name_ja': 'テスト ひらがな 大学',
            'organizational_unit': 'テスト ひらがな 学部',
            'organizational_unit_ja': 'テスト ひらがな 学部',
        },
    },
]

if SHIBBOLETH_ENABLED:
    INSTITUTION_NAME = 'RDM E2E Institution'
    Institution.objects.create(
        _id='e2esh', name=INSTITUTION_NAME, domains=['e2e.test'],
        logo_name='e2esh-shield.png',
        email_domains=['example.com'], delegation_protocol='saml-shib',
        login_url='http://192.168.168.167:18088/Shibboleth.sso/Login',
    )
    test_users = test_users[:3]
    for user_data in test_users:
        # Staff privileges must come from the IdP entitlement at login.
        user_data['is_superuser'] = False
        user_data['is_staff'] = False

def create_rdmuserkey(user):
    # このスクリプトは `manage.py shell < file` で exec されるため、
    # 関数内で使うシンボルは関数内で import する（トップレベル import は関数から見えない）
    import hashlib
    from django.utils import timezone
    from osf.models.rdm_user_key import RdmUserKey

    PRIVATE_KEY_VALUE = 1
    PUBLIC_KEY_VALUE = 2

    if RdmUserKey.objects.filter(guid=user.id).exists():
        print(f"RdmUserKey already exists for user: {user.username}")
        return
    
    now = timezone.now()
    date_hash = hashlib.md5(now.strftime('%Y%m%d%H%M%S').encode('utf-8')).hexdigest()
    pvt_key_name = f'{user._id}_{date_hash}_pvt.pem'
    pub_key_name = f'{user._id}_{date_hash}_pub.pem'

    pvt_key = RdmUserKey()
    pvt_key.guid = user.id
    pvt_key.key_name = pvt_key_name
    pvt_key.key_kind = PRIVATE_KEY_VALUE
    pvt_key.created_time = now
    pvt_key.save()

    pub_key = RdmUserKey()
    pub_key.guid = user.id
    pub_key.key_name = pub_key_name
    pub_key.key_kind = PUBLIC_KEY_VALUE
    pub_key.created_time = now
    pub_key.save()

    print(f"Created RdmUserKey (pvt+pub) for user: {user.username}")


for user_data in test_users:
    username = user_data['username']
    if not OSFUser.objects.filter(username=username).exists():
        # Create user manually instead of using create_user
        user = OSFUser(
            username=username,
            fullname=user_data['fullname'],
            given_name=user_data['given_name'],
            family_name=user_data['family_name'],
            given_name_ja=user_data['given_name_ja'],
            family_name_ja=user_data['family_name_ja'],
            is_active=True,
            date_registered=timezone.now()
        )
        user.set_password(user_data['password'])
        if SHIBBOLETH_ENABLED:
            user.eppn = username.split('@')[0] + '@e2e.test'
        user.save()
        # Set additional fields after save
        user.is_registered = True
        user.date_confirmed = timezone.now()
        user.have_email = True

        # Set jobs and schools for profile completion (required for is_full_account_required_info)
        # Structure must match unserialize_job in website/profile/views.py
        if 'jobs' in user_data:
            user.jobs = user_data['jobs']
        else:
            user_institution = user_data.get('institution', INSTITUTION_NAME)
            user.jobs = [{
                'institution': user_institution,
                'department': None,
                'institution_ja': user_institution,
                'department_ja': None,
                'title': None,
                'startMonth': None,
                'startYear': None,
                'endMonth': None,
                'endYear': None,
                'ongoing': None,
            }]
        if 'schools' in user_data:
            user.schools = user_data['schools']

        # Set superuser if specified
        if user_data.get('is_superuser', False):
            user.is_superuser = True
            user.is_staff = True
        # Set staff if specified (without superuser)
        elif user_data.get('is_staff', False):
            user.is_staff = True
        user.save()
        
        # Create email for the user
        user.emails.create(address=username)
        print(f"Created test user: {username}")

        # Set IdP attributes if specified (used by "IdPプロフィールから読込み" button on profile edit)
        if 'idp_attr' in user_data:
            ext, _ = UserExtendedData.objects.get_or_create(user=user)
            ext.set_idp_attr(user_data['idp_attr'])
            print(f"Set IdP attributes for {username}")
        
        # Federated login checks for an existing user key before allowing access.
        if WIKI_ENABLED or SHIBBOLETH_ENABLED:
            create_rdmuserkey(user)
        
        # Skip project creation for dedicated CI users (e.g. project limit test user)
        if user_data.get('skip_project', False):
            print(f"Skipping project creation for {username} (skip_project=True)")
        else:
            # Create a project for the new user
            project = Node(
                title=f"Test Project for {user_data['fullname']}",
                creator=user,
                category="project",
                is_public=False
            )
            project.save()
            print(f"Created test project: {project._id} for user: {username}")
            # Output for CI config
            print(f"PROJECT_ID_{username}: {project._id}")
            print(f"PROJECT_NAME_{username}: {project.title}")
    else:
        print(f"Test user already exists: {username}")
        user = OSFUser.objects.get(username=username)

        # Update jobs if specified
        if 'jobs' in user_data:
            user.jobs = user_data['jobs']
            print(f"Updated jobs for {username}")

        # Update schools if specified
        if 'schools' in user_data:
            user.schools = user_data['schools']
            print(f"Updated schools for {username}")

        if 'jobs' in user_data or 'schools' in user_data:
            user.save()

        # Update IdP attributes if specified
        if 'idp_attr' in user_data:
            ext, _ = UserExtendedData.objects.get_or_create(user=user)
            ext.set_idp_attr(user_data['idp_attr'])
            print(f"Updated IdP attributes for {username}")

        # Create user key (only needed when Wiki is enabled)
        if WIKI_ENABLED:
            create_rdmuserkey(user)

        # Skip project check for dedicated users that should not have projects
        if user_data.get('skip_project', False):
            print(f"Skipping project creation for {username} (skip_project=True)")
        else:
            # Ensure existing user has at least one project
            if not user.nodes.filter(category='project').exists():
                project = Node(
                    title=f"Test Project for {user.fullname}",
                    creator=user,
                    category="project",
                    is_public=False
                )
                project.save()
                print(f"Created test project: {project._id} for existing user: {username}")
            else:
                project = user.nodes.filter(category='project').first()
            # Output for CI config
            print(f"PROJECT_ID_{username}: {project._id}")
            print(f"PROJECT_NAME_{username}: {project.title}")

# Create groups for Mapcore group tests in CI
# Only executed when running the user-mapcore-group test group (MAPCORE_GROUP_ENABLED=true)
if MAPCORE_GROUP_ENABLED:
    from osf.models.mapcore_group import MapCoreGroup
    from osf.models.mapcore_user_group import MapCoreUserGroup

    mapcore_groups_data = [
        {
            'group_id': 'GroupA',
            'usernames': [
                'teststaff@example.com',
                'testuser2@example.com',
            ],
        },
        {
            'group_id': 'GroupB',
            'usernames': [
                'teststaff@example.com',
                'testuser6@example.com',
            ],
        },
        {
            'group_id': 'GroupC',
            'usernames': [
                'teststaff@example.com',
                'testuser4@example.com',
            ],
        },
        {
            'group_id': 'GroupD',
            'usernames': [
                'teststaff@example.com',
                'testuser5@example.com',
            ],
        },
    ]

    for group_data in mapcore_groups_data:
        group, created = MapCoreGroup.objects.get_or_create(_id=group_data['group_id'])
        if created:
            print(f"Created MapCoreGroup: {group._id}")
        else:
            print(f"MapCoreGroup already exists: {group._id}")

        for username in group_data['usernames']:
            user = OSFUser.objects.filter(username=username).first()
            if user is None:
                raise RuntimeError(f'MAPCORE setup failed: user not found: {username}')

            user_group, created = MapCoreUserGroup.objects.get_or_create(
                mapcore_group=group,
                user=user,
                defaults={'is_deleted': False},
            )
            if created:
                print(f"Created MapCoreUserGroup: {user.username} -> {group._id}")
            else:
                if user_group.is_deleted:
                    user_group.is_deleted = False
                    user_group.save()
                    print(f"Restored MapCoreUserGroup: {user.username} -> {group._id}")
                else:
                    print(f"MapCoreUserGroup already exists: {user.username} -> {group._id}")

# Affiliate users with institution
for user_data in test_users:
    user = OSFUser.objects.get(username=user_data['username'])
    user_institution = user_data.get('institution', INSTITUTION_NAME)
    inst = Institution.objects.get(name=user_institution)
    if inst not in user.affiliated_institutions.all():
        user.affiliated_institutions.add(inst)
        user.save()
        print(f"Affiliated {user.username} with {inst.name}")
    else:
        print(f"User {user.username} already affiliated with {inst.name}")

# Output own/other-institution user GUIDs for institutional admin tests
# testuser2: same institution as teststaff, testuser3: different institution from testuser2
if INSTITUTIONAL_ADMIN_AUTHORIZATION_ENABLED or INSTITUTIONAL_ADMIN_FEATURES_ENABLED:
    affiliations = {}
    for username in ['teststaff@example.com', 'testuser2@example.com', 'testuser3@example.com']:
        user = OSFUser.objects.filter(username=username).first()
        if user is None:
            raise RuntimeError(f'User GUID output failed: user not found: {username}')
        institutions = list(user.affiliated_institutions.all())
        if len(institutions) != 1:
            raise RuntimeError(f'User GUID output failed: {username} must belong to exactly one institution: {[i.name for i in institutions]}')
        affiliations[username] = (user, institutions[0])

    _, staff_institution = affiliations['teststaff@example.com']
    testuser2, testuser2_institution = affiliations['testuser2@example.com']
    testuser3, testuser3_institution = affiliations['testuser3@example.com']
    if testuser2_institution != staff_institution:
        raise RuntimeError(f'User GUID output failed: testuser2 must belong to the same institution as teststaff: {testuser2_institution.name} / {staff_institution.name}')
    if testuser3_institution == testuser2_institution:
        raise RuntimeError(f'User GUID output failed: testuser3 must belong to a different institution from testuser2: {testuser3_institution.name}')

    print(f"USER_GUID_testuser2@example.com: {testuser2._id}")
    print(f"USER_GUID_testuser3@example.com: {testuser3._id}")

# Create provider/registration/preprint/collection data for institutional admin authorization CI tests
# Setting institution storage to s3compatsigv4 for institutional admin authorization CI tests
# Only executed when running the "admin-institutional-admin-authorization" test group (INSTITUTIONAL_ADMIN_AUTHORIZATION_ENABLED=true)
if INSTITUTIONAL_ADMIN_AUTHORIZATION_ENABLED:
    user = OSFUser.objects.filter(username='testuser2@example.com').first()
    if user is None:
        raise RuntimeError('Provider setup failed: user not found: testuser2@example.com')

    project = user.nodes.filter(category='project', is_deleted=False).first()
    if project is None:
        raise RuntimeError('Provider setup failed: project of user not found: testuser2@example.com')

    # Create registration provider and link to a registration
    REGISTRATION_PROVIDER_ID = 'osf'
    REGISTRATION_PROVIDER_NAME = 'OSF Registries'

    if not RegistrationProvider.objects.filter(_id=REGISTRATION_PROVIDER_ID).exists():
        reg_provider = RegistrationProvider(
            _id=REGISTRATION_PROVIDER_ID,
            name=REGISTRATION_PROVIDER_NAME,
        )
        reg_provider._creator = user
        reg_provider.save()
        print(f"Created RegistrationProvider: {REGISTRATION_PROVIDER_ID}")
    else:
        reg_provider = RegistrationProvider.objects.get(_id=REGISTRATION_PROVIDER_ID)
        print(f"RegistrationProvider already exists: {REGISTRATION_PROVIDER_ID}")

    if reg_provider.registrations.count() == 0:
        schema = RegistrationSchema.objects.filter(active=True).first()
        if schema is None:
            schema, created = RegistrationSchema.objects.get_or_create(
                name='Test Schema',
                schema_version=1,
                defaults={
                    'schema': {'pages': [], 'name': 'Test Schema'},
                    'active': True,
                }
            )
            if created:
                print(f"Created RegistrationSchema: {schema.name} v{schema.schema_version}")
            else:
                schema.active = True
                schema.save()
                print(f"Activated existing RegistrationSchema: {schema.name} v{schema.schema_version}")
        if not reg_provider.schemas.filter(id=schema.id).exists():
            reg_provider.schemas.add(schema)
            print(f"Linked schema '{schema.name}' to provider '{REGISTRATION_PROVIDER_ID}'")
        auth = Auth(user=user)
        original_archiver_setting = settings.ENABLE_ARCHIVER
        settings.ENABLE_ARCHIVER = False
        try:
            draft = DraftRegistration.create_from_node(
                user=user,
                schema=schema,
                node=project,
                provider=reg_provider,
            )
            registration = draft.register(auth=auth, save=True)
            print(f"Created Registration: {registration._id} linked to provider: {REGISTRATION_PROVIDER_ID}")
        finally:
            settings.ENABLE_ARCHIVER = original_archiver_setting
    else:
        print(f"Registration already linked to provider: {REGISTRATION_PROVIDER_ID}")

    # Create preprint provider and link to a preprint
    PREPRINT_PROVIDER_ID = 'osf'
    PREPRINT_PROVIDER_NAME = 'Open Science Framework'

    if not PreprintProvider.objects.filter(_id=PREPRINT_PROVIDER_ID).exists():
        preprint_provider = PreprintProvider(
            _id=PREPRINT_PROVIDER_ID,
            name=PREPRINT_PROVIDER_NAME,
        )
        preprint_provider._creator = user
        preprint_provider.save()
        print(f"Created PreprintProvider: {PREPRINT_PROVIDER_ID}")
    else:
        preprint_provider = PreprintProvider.objects.get(_id=PREPRINT_PROVIDER_ID)
        print(f"PreprintProvider already exists: {PREPRINT_PROVIDER_ID}")

    if preprint_provider.preprints.count() == 0:
        preprint = Preprint(
            provider=preprint_provider,
            title='Test Preprint',
            creator=user,
            description='Test preprint for setup',
            is_public=True,
        )
        preprint.save()
        print(f"Created Preprint: {preprint._id} linked to provider: {PREPRINT_PROVIDER_ID}")
    else:
        print(f"Preprint already linked to provider: {PREPRINT_PROVIDER_ID}")

    # Create collection provider and add a project submission
    COLLECTION_PROVIDER_ID = 'idtest'
    COLLECTION_PROVIDER_NAME = 'OSF Collection'
    if not CollectionProvider.objects.filter(_id=COLLECTION_PROVIDER_ID).exists():
        provider = CollectionProvider(
            _id=COLLECTION_PROVIDER_ID,
            name=COLLECTION_PROVIDER_NAME,
        )
        provider._creator = user
        provider.save()
        print(f"Created CollectionProvider: {COLLECTION_PROVIDER_ID}")
    else:
        provider = CollectionProvider.objects.get(_id=COLLECTION_PROVIDER_ID)
        print(f"CollectionProvider already exists: {COLLECTION_PROVIDER_ID}")

    if not provider.primary_collection:
        print(f"primary_collection not found for {COLLECTION_PROVIDER_ID}, creating manually...")
        c = Collection(
            title=f"{provider.name}'s Collection",
            creator=user,
            provider=provider,
            is_promoted=True,
            is_public=True,
        )
        c.save()
        provider.primary_collection = c
        provider.save()
        print(f"Created primary_collection for {COLLECTION_PROVIDER_ID}")

    if not provider.primary_collection.collectionsubmission_set.filter(guid=project.guids.first()).exists():
        provider.primary_collection.collect_object(project, user)
        print(f"Added project {project._id} to collection {COLLECTION_PROVIDER_ID}")
    else:
        print(f"Project {project._id} already in collection {COLLECTION_PROVIDER_ID}")
        
    # Set institution storage to s3compatsigv4
    S3COMPATSIGV4_INST_STORAGE_NAME = os.environ.get('S3COMPATSIGV4_INST_STORAGE_NAME', 'MinIO (CI)')
    S3COMPATSIGV4_INST_HOST = os.environ.get('S3COMPATSIGV4_INST_HOST', 'minio:9000')
    S3COMPATSIGV4_INST_ACCESS_KEY = os.environ.get('S3COMPATSIGV4_INST_ACCESS_KEY', 'accesskey')
    S3COMPATSIGV4_INST_SECRET_KEY = os.environ.get('S3COMPATSIGV4_INST_SECRET_KEY', 'secretkey')
    S3COMPATSIGV4_INST_BUCKET = os.environ.get('S3COMPATSIGV4_INST_BUCKET', 'bucket-test')
    S3COMPATSIGV4_INST_REGION = os.environ.get('S3COMPATSIGV4_INST_REGION', 'us-east-1')

    try:
        s3_institution = Institution.objects.get(name=INSTITUTION_NAME)
    except Institution.DoesNotExist:
        raise RuntimeError(f"Institution '{INSTITUTION_NAME}' not found")
    print(f"INSTITUTION_ID_VT: {s3_institution.id}")

    try:
        other_institution = Institution.objects.get(name='Massachusetts Institute of Technology [Test]')
    except Institution.DoesNotExist:
        raise RuntimeError("Institution 'Massachusetts Institute of Technology [Test]' not found")
    print(f"INSTITUTION_ID_MIT: {other_institution.id}")

    s3_institution_guid = s3_institution._id
    wb_credentials = {
        'storage': {
            'access_key': S3COMPATSIGV4_INST_ACCESS_KEY,
            'secret_key': S3COMPATSIGV4_INST_SECRET_KEY,
            'host': S3COMPATSIGV4_INST_HOST,
        }
    }
    wb_settings = {
        'storage': {
            'folder': '',
            'encrypt_uploads': False,
            'bucket': S3COMPATSIGV4_INST_BUCKET,
            'provider': 's3compatsigv4',
            'type': Region.INSTITUTIONS,
            'region': S3COMPATSIGV4_INST_REGION,
        }
    }
    try:
        region = Region.objects.get(_id=s3_institution_guid)
        region.name = S3COMPATSIGV4_INST_STORAGE_NAME
        region.waterbutler_credentials = wb_credentials
        region.waterbutler_settings = wb_settings
        region.save()
        print(f"Updated Region storage to s3compatsigv4 for institution: {s3_institution_guid}")
    except Region.DoesNotExist:
        default_region = Region.objects.first()
        Region.objects.create(
            _id=s3_institution_guid,
            name=S3COMPATSIGV4_INST_STORAGE_NAME,
            waterbutler_credentials=wb_credentials,
            waterbutler_url=default_region.waterbutler_url,
            mfr_url=default_region.mfr_url,
            waterbutler_settings=wb_settings,
        )
        print(f"Created Region storage s3compatsigv4 for institution: {s3_institution_guid}")
