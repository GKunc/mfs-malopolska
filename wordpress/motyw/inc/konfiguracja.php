<?php
/**
 * Konfiguracja po imporcie treści (Wygląd → Konfiguracja MFS, a do pierwszego uruchomienia także komunikat w kokpicie).
 *
 * Ustawia: stronę główną i stronę z aktualnościami, adresy wpisów /aktualnosci/nazwa-wpisu/,
 * menu w nagłówku i w stopce, kategorię domyślną, strefę czasową i format daty, zamknięte komentarze.
 * Można ją uruchomić ponownie: istniejących menu nie zmienia.
 */

defined( 'ABSPATH' ) || exit;

const MFS_MENU_GLOWNE = array(
	array( 'aktualnosci', 'Aktualności', '' ),
	array( 'druki', 'Druki', '' ),
	array( 'regulaminy', 'Regulaminy', '' ),
	array( 'wyniki', 'Wyniki', '' ),
	array( 'federacja', 'Federacja', '' ),
	array( 'kontakt', 'Kontakt', 'btn btn--small' ),
);
const MFS_MENU_STOPKA = array(
	array( 'aktualnosci', 'Aktualności', '' ),
	array( 'druki', 'Druki', '' ),
	array( 'druki/rodo', 'RODO', '' ),
	array( 'regulaminy', 'Regulaminy', '' ),
	array( 'wyniki', 'Wyniki', '' ),
	array( 'federacja', 'Federacja', '' ),
	array( 'kontakt', 'Kontakt', '' ),
	array( 'linki', 'Przydatne linki', '' ),
);

add_action( 'admin_menu', 'mfs_strona_konfiguracji' );
function mfs_strona_konfiguracji() {
	add_theme_page( 'Konfiguracja MFS', 'Konfiguracja MFS', 'manage_options', 'mfs-konfiguracja', 'mfs_widok_konfiguracji' );
}

function mfs_formularz_konfiguracji( $etykieta ) {
	?>
	<form method="post" action="<?php echo esc_url( admin_url( 'admin-post.php' ) ); ?>">
		<input type="hidden" name="action" value="mfs_konfiguracja">
		<?php wp_nonce_field( 'mfs_konfiguracja' ); ?>
		<?php submit_button( $etykieta, 'primary', 'submit', false ); ?>
	</form>
	<?php
}

function mfs_widok_konfiguracji() {
	$tresc = (bool) get_page_by_path( 'strona-glowna' );
	?>
	<div class="wrap">
		<h1>Konfiguracja MFS</h1>
		<?php if ( ! $tresc ) : ?>
			<p><strong>Najpierw zaimportuj treść:</strong> Narzędzia → Import → WordPress, plik <code>mfs-tresc.xml</code>.</p>
		<?php endif; ?>
		<p>Przycisk ustawia:</p>
		<ul style="list-style:disc;padding-left:1.5em">
			<li>nazwę witryny i opis (tylko za pierwszym razem; potem zmienisz je w Ustawienia → Ogólne),</li>
			<li>stronę główną („Strona główna”) i stronę z aktualnościami („Aktualności”),</li>
			<li>adresy wpisów <code>/aktualnosci/nazwa-wpisu/</code>,</li>
			<li>menu w nagłówku („Menu główne”) i w stopce („Stopka”), jeśli jeszcze ich nie ma,</li>
			<li>kategorię domyślną wpisów „Komunikaty”, strefę czasową Europe/Warsaw, format daty „4 listopada 2026”,</li>
			<li>wyłączenie komentarzy w nowych wpisach.</li>
		</ul>
		<p>Menu zmienisz później w Wygląd → Menu, a nazwy zakładek działu w polu własnym „etykieta_zakladki” strony.</p>
		<?php if ( $tresc ) : ?>
			<?php mfs_formularz_konfiguracji( get_option( 'mfs_konfiguracja' ) ? 'Skonfiguruj ponownie' : 'Skonfiguruj stronę' ); ?>
		<?php endif; ?>
	</div>
	<?php
}

add_action( 'admin_notices', 'mfs_komunikat_konfiguracji' );
function mfs_komunikat_konfiguracji() {
	if ( ! current_user_can( 'manage_options' ) ) {
		return;
	}
	if ( isset( $_GET['mfs-konfiguracja'] ) ) { // phpcs:ignore WordPress.Security.NonceVerification.Recommended -- tylko komunikat.
		$ok = 'ok' === $_GET['mfs-konfiguracja']; // phpcs:ignore WordPress.Security.NonceVerification.Recommended
		printf(
			'<div class="notice notice-%s is-dismissible"><p>%s</p></div>',
			$ok ? 'success' : 'error',
			$ok ? 'Strona MFS jest skonfigurowana: strona główna, aktualności, menu i adresy wpisów są ustawione. <a href="' . esc_url( home_url( '/' ) ) . '">Zobacz stronę</a>.'
				: 'Nie znaleziono zaimportowanych stron. Zaimportuj plik mfs-tresc.xml (Narzędzia → Import → WordPress) i spróbuj ponownie.'
		);
		return;
	}
	if ( get_option( 'mfs_konfiguracja' ) || ( isset( $_GET['page'] ) && 'mfs-konfiguracja' === $_GET['page'] ) ) { // phpcs:ignore WordPress.Security.NonceVerification.Recommended
		return;
	}
	echo '<div class="notice notice-info"><p><strong>Motyw MFS:</strong> ';
	if ( get_page_by_path( 'strona-glowna' ) ) {
		echo 'treść jest zaimportowana. Dokończ konfigurację: strona główna, aktualności, menu i adresy wpisów.</p>';
		mfs_formularz_konfiguracji( 'Skonfiguruj stronę' );
		echo '<p></p>';
	} else {
		echo 'zaimportuj treść strony (Narzędzia → Import → WordPress, plik <code>mfs-tresc.xml</code>), a potem wróć tutaj, żeby dokończyć konfigurację.</p>';
	}
	echo '</div>';
}

add_action( 'admin_post_mfs_konfiguracja', 'mfs_konfiguruj' );
function mfs_konfiguruj() {
	if ( ! current_user_can( 'manage_options' ) ) {
		wp_die( 'Brak uprawnień.' );
	}
	check_admin_referer( 'mfs_konfiguracja' );

	$glowna = get_page_by_path( 'strona-glowna' );
	$wpisy  = get_page_by_path( 'aktualnosci' );
	if ( ! $glowna || ! $wpisy ) {
		wp_safe_redirect( admin_url( 'themes.php?page=mfs-konfiguracja&mfs-konfiguracja=brak' ) );
		exit;
	}

	if ( ! get_option( 'mfs_konfiguracja' ) ) {
		update_option( 'blogname', 'Małopolska Federacja Sportu' );
		update_option( 'blogdescription', 'Szkolenie i współzawodnictwo sportowe młodzieży w Małopolsce' );
	}
	update_option( 'show_on_front', 'page' );
	update_option( 'page_on_front', $glowna->ID );
	update_option( 'page_for_posts', $wpisy->ID );
	update_option( 'timezone_string', 'Europe/Warsaw' );
	update_option( 'date_format', 'j F Y' );
	update_option( 'time_format', 'H:i' );
	update_option( 'start_of_week', 1 );
	update_option( 'default_comment_status', 'closed' );
	update_option( 'default_ping_status', 'closed' );

	$komunikaty = get_term_by( 'slug', 'komunikaty', 'category' );
	if ( $komunikaty ) {
		update_option( 'default_category', $komunikaty->term_id );
	}

	global $wp_rewrite;
	$wp_rewrite->set_permalink_structure( '/aktualnosci/%postname%/' );
	flush_rewrite_rules();

	$miejsca = get_nav_menu_locations();
	foreach ( array(
		'glowne' => array( 'Menu główne', MFS_MENU_GLOWNE ),
		'stopka' => array( 'Stopka', MFS_MENU_STOPKA ),
	) as $miejsce => $menu ) {
		$istniejace = wp_get_nav_menu_object( $menu[0] );
		$menu_id    = $istniejace ? $istniejace->term_id : mfs_utworz_menu( $menu[0], $menu[1] );
		if ( empty( $miejsca[ $miejsce ] ) && $menu_id ) {
			$miejsca[ $miejsce ] = $menu_id;
		}
	}
	set_theme_mod( 'nav_menu_locations', $miejsca );

	update_option( 'mfs_konfiguracja', gmdate( 'c' ) );
	wp_safe_redirect( admin_url( 'themes.php?page=mfs-konfiguracja&mfs-konfiguracja=ok' ) );
	exit;
}

function mfs_utworz_menu( $nazwa, $pozycje ) {
	$menu_id = wp_create_nav_menu( $nazwa );
	if ( is_wp_error( $menu_id ) ) {
		return 0;
	}
	foreach ( $pozycje as $kolejnosc => $pozycja ) {
		list( $sciezka, $etykieta, $klasy ) = $pozycja;
		$strona                            = get_page_by_path( $sciezka );
		if ( ! $strona ) {
			continue;
		}
		wp_update_nav_menu_item(
			$menu_id,
			0,
			array(
				'menu-item-title'     => $etykieta,
				'menu-item-object'    => 'page',
				'menu-item-object-id' => $strona->ID,
				'menu-item-type'      => 'post_type',
				'menu-item-status'    => 'publish',
				'menu-item-classes'   => $klasy,
				'menu-item-position'  => $kolejnosc + 1,
			)
		);
	}
	return $menu_id;
}
